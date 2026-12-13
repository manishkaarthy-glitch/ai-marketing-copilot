"""SaaS-ready Gemini function-calling agent accepting preloaded Supabase CaseEvidence."""

from __future__ import annotations

import json
import os
import random
import re
import time
from datetime import datetime, timezone
from typing import Any, Optional

from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from app.engine.budget_optimizer import (
    enforce_financial_constraints,
    optimize_budget as run_budget_optimization,
)
from app.engine.campaign_analyzer import (
    analyze_ab_tests,
    analyze_delivery_patterns,
    compare_candidates,
    evaluate_test_feasibility,
    project_reservation_net_value,
)
from app.engine.media_inspector import (
    MediaBytesLoader,
    MediaInspectionResult,
    inspect_ad_media,
    sanitize_secret,
    should_inspect_media,
)
from app.engine.models import CaseEvidence, MarketingRequest
from app.engine.schemas import (
    CampaignPlanOutput,
    ComparisonItem,
    CreativeRecommendationItem,
    EvidenceRefItem,
)

DEFAULT_AGENT_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")

_SYSTEM_INSTRUCTION = """You are AI Marketing Copilot, a senior agency strategist.
Produce an evidence-backed campaign budget, creative, and A/B testing plan for ONE marketing request.

Rules you MUST follow:
1. A compact, as_of-filtered Python evidence and budget-optimization bundle is provided in the prompt.
   - If prose specifies custom per-ad unit values or minimum outcome rules, call `optimize_budget`.
   - If prose specifies test prices or a deadline, call `evaluate_test_feasibility`.
   - If prose specifies fixed reservation-block projections, call `project_reservation_net_value`.
   - Call `inspect_ad_media` selectively (max 1-2 ads) ONLY when visual/video/timestamp details matter.
2. Never invent historical numbers, dates, IDs, or metrics. Cite only real record IDs from the evidence bundle (or "brief" when referencing the campaign brief).
3. Strictly obey `as_of`. Pending reports keep `status: "pending"`, `value: null`, `meets_limit: null`.
4. NEVER subtract historical `spend_usd` from `budget_usd`, `scope.max_spend_usd`, or `ad_limits.max_spend_usd`.
5. NEVER include an entry in `allocations_json` with `allocation_usd <= 0`.
6. Directly and thoroughly answer the user's exact `question` inside `rationale`:
   - State the exact dollar split across winning `ad_variant_id` + `scope_id` placements and their confirmed primary/secondary metrics.
   - Explain clearly why any excluded, ineligible, high-risk (secondary guardrail breach), or pending placements were blocked or held back, and why any `unallocated_budget_usd` reserve remains.
7. ALWAYS populate `creative_recommendations_json` with 2 to 3 concrete, actionable creative & copy recommendations:
   - Reference real `ad_variant_id`s (or `null` if the campaign has no ads yet), specific elements (`"opening_hook"`, `"ad_copy"`, `"cta"`, `"visual_framing"`, `"offer_clarity"`), concrete `proposed_change`, data-backed `reason`, and real `source_id` (`ad_id`, `segment_report_id`, `delivery_id`, or `"brief"`).
8. ALWAYS populate `comparisons_json` with rich A/B testing intelligence:
   - Include an `"analyzed"` item (`comparison_id` + quantitative `finding`, flagging any confounded variables) for every completed A/B test in the evidence bundle.
   - ALSO include at least 1 `"proposed"` controlled follow-up A/B experiment (`"status": "proposed"`, `"comparison_id": null`, 2 clear `"arms"`, 1 isolated variable in `"varied"`, controlled `"held_fixed"`, and a quantitative `"decision_rule"` tied to `success_event` and `secondary_metric`, plus `"estimated_cost_usd"`, `"available_for_test_usd"`, `"fits_budget"` when applicable). Note: proposed test cost is informational and NEVER subtracted from `unallocated_budget_usd`.
9. Output ONLY one valid JSON object with these exact top-level keys:
   - "case_id": string
   - "allocations_json": [{"ad_variant_id": str, "scope": {"scope_id": str}, "allocation_usd": number}]
   - "unallocated_budget_usd": number
   - "decision_metrics_json": [] (leave empty array `[]` unless custom prose override requires custom metrics)
   - "creative_recommendations_json": [{"ad_variant_id": str|null, "element": str, "proposed_change": str, "reference": str (optional), "reason": str (optional), "source_id": str (optional)}]
   - "comparisons_json": [{"status": "analyzed"|"proposed", "comparison_id": str|null, "arms": [str], "varied": [str], "held_fixed": [str], "finding": str (only if analyzed), "decision_rule": str (only if proposed), "estimated_cost_usd": number (optional), "available_for_test_usd": number (optional), "fits_budget": bool (optional), "fits_deadline": bool (optional)}]
   - "evidence_refs_json": [{"source_id": str, "detail": str}]
   - "rationale": string
"""

_TRANSIENT_ERR_MARKERS = (
    "429",
    "resource_exhausted",
    "rate limit",
    "500",
    "502",
    "503",
    "504",
    "unavailable",
    "timeout",
    "timed out",
)
_RETRY_AFTER_RE = re.compile(r"retry in (\d+(?:\.\d+)?)s", re.IGNORECASE)


class ToolCallRecord(BaseModel):
    iteration: int
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    success: bool
    result_summary: str
    error: Optional[str] = None


class TokenUsageSummary(BaseModel):
    model: str
    model_calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0


class AgentCaseTrace(BaseModel):
    case_id: str
    started_at: str
    finished_at: str
    model: str
    iterations: int = 0
    tool_calls: list[ToolCallRecord] = Field(default_factory=list)
    media_inspections: list[MediaInspectionResult] = Field(default_factory=list)
    token_usage: TokenUsageSummary
    constraint_violations_corrected: list[str] = Field(default_factory=list)
    status: str
    error: Optional[str] = None


class AgentRunResult(BaseModel):
    plan: CampaignPlanOutput
    trace: AgentCaseTrace


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _extract_json_object(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        cleaned = cleaned[start : end + 1]
    return json.loads(cleaned)


def _record_response_usage(usage_tracker: TokenUsageSummary, response: Any) -> None:
    usage_tracker.model_calls += 1
    meta = getattr(response, "usage_metadata", None)
    if meta is None:
        return
    in_tok = int(getattr(meta, "prompt_token_count", 0) or 0)
    out_tok = int(getattr(meta, "candidates_token_count", 0) or 0)
    tot_tok = int(getattr(meta, "total_token_count", 0) or (in_tok + out_tok))
    usage_tracker.input_tokens += in_tok
    usage_tracker.output_tokens += out_tok
    usage_tracker.total_tokens += tot_tok


def _backup_models(primary: str) -> list[str]:
    raw = os.environ.get("GEMINI_FALLBACK_MODELS", "gemini-3.1-flash-lite")
    return [m.strip() for m in raw.split(",") if m.strip() and m.strip() != primary]


def _generate_with_retry(
    client: Any,
    model_name: str,
    contents: list[Any],
    config: types.GenerateContentConfig,
    max_attempts: int = 3,
) -> Any:
    """Retry transient errors on the primary model, then try backup models once each."""
    try:
        return _generate_on_model(client, model_name, contents, config, max_attempts)
    except Exception as primary_exc:
        if not any(m in str(primary_exc).lower() for m in _TRANSIENT_ERR_MARKERS):
            raise
        last_exc: Exception = primary_exc
        for backup in _backup_models(model_name):
            try:
                return _generate_on_model(client, backup, contents, config, max_attempts=2)
            except Exception as backup_exc:  # noqa: BLE001
                last_exc = backup_exc
        raise last_exc


def _generate_on_model(
    client: Any,
    model_name: str,
    contents: list[Any],
    config: types.GenerateContentConfig,
    max_attempts: int = 3,
) -> Any:
    last_exc: Optional[Exception] = None
    for attempt in range(1, max_attempts + 1):
        try:
            return client.models.generate_content(
                model=model_name, contents=contents, config=config
            )
        except Exception as exc:
            last_exc = exc
            msg = str(exc).lower()
            is_transient = any(m in msg for m in _TRANSIENT_ERR_MARKERS)
            if attempt >= max_attempts or not is_transient:
                raise
            match = _RETRY_AFTER_RE.search(str(exc))
            if match:
                delay = float(match.group(1))
                if delay > 45.0:
                    raise
                time.sleep(min(delay + 1.0, 30.0))
            else:
                time.sleep(1.5 * (2 ** (attempt - 1)) + random.uniform(0.0, 0.4))
    raise last_exc  # pragma: no cover


def _build_default_creative_recommendations(
    evidence: CaseEvidence, opt: Any
) -> list[CreativeRecommendationItem]:
    """Build deterministic, evidence-backed creative recommendations when the LLM omits them."""
    req = evidence.request
    recs: list[CreativeRecommendationItem] = []

    # 1. Check video segment drop-off / CTA hotspots
    for deliv in evidence.deliveries:
        if deliv.video_segments:
            best_cta_seg = max(deliv.video_segments, key=lambda s: s.cta_clicks or 0)
            first_seg = deliv.video_segments[0]
            drop_pct = (
                round(100.0 * (first_seg.playbacks_at_start - first_seg.playbacks_at_end) / first_seg.playbacks_at_start, 1)
                if first_seg.playbacks_at_start > 0
                else 0.0
            )
            recs.append(
                CreativeRecommendationItem(
                    ad_variant_id=deliv.ad_id,
                    element="opening_video_hook",
                    proposed_change=(
                        f"Move the high-converting visual from {best_cta_seg.segment_start_ms // 1000}s–"
                        f"{best_cta_seg.segment_end_ms // 1000}s into the 0s–3s opening frame."
                    ),
                    reason=(
                        f"First {first_seg.segment_end_ms // 1000}s loses {drop_pct}% of viewers, while "
                        f"{best_cta_seg.segment_report_id} drives {best_cta_seg.cta_clicks or 0} CTA clicks."
                    ),
                    source_id=best_cta_seg.segment_report_id,
                )
            )
            break

    # 2. Check secondary-guardrail blocked ads (e.g. high refund/rejection/uninstall copy)
    ad_map = {a.ad_id: a for a in evidence.ads}
    for dm in opt.decision_metrics:
        if dm.secondary.meets_limit is False:
            ad_obj = ad_map.get(dm.ad_variant_id)
            recs.append(
                CreativeRecommendationItem(
                    ad_variant_id=dm.ad_variant_id,
                    element="offer_expectation_alignment",
                    proposed_change=(
                        "Replace exaggerated urgency/clickbait copy with explicit product eligibility, "
                        "pricing, and fulfillment terms before the click."
                    ),
                    reference=ad_obj.ad_copy if ad_obj else None,
                    reason=(
                        f"{dm.ad_variant_id} breached {dm.secondary.name} at {dm.secondary.value}% "
                        f"(limit {dm.secondary.operator} {dm.secondary.limit}%)."
                    ),
                    source_id=dm.ad_variant_id,
                )
            )
            break

    # 3. Reinforce top winning ad or provide launch creative guidance if campaign has no ads yet
    if opt.allocations:
        top_alloc = opt.allocations[0]
        top_ad = ad_map.get(top_alloc.ad_variant_id)
        recs.append(
            CreativeRecommendationItem(
                ad_variant_id=top_alloc.ad_variant_id,
                element="cta_and_value_prop",
                proposed_change=(
                    f"Create a fresh hook variation preserving {top_alloc.ad_variant_id}'s "
                    f"'{top_ad.cta if (top_ad and top_ad.cta) else 'Direct Action'}' CTA and core offer clarity "
                    f"to expand capacity in {top_alloc.scope.scope_id}."
                ),
                reason=(
                    f"{top_alloc.ad_variant_id} is the strongest verified performer for '{req.success_event}' "
                    f"within the {req.secondary_metric} guardrail."
                ),
                source_id=top_alloc.ad_variant_id,
            )
        )
    elif evidence.ads:
        first_ad = evidence.ads[0]
        recs.append(
            CreativeRecommendationItem(
                ad_variant_id=first_ad.ad_id,
                element="ad_copy_and_cta",
                proposed_change=(
                    f"Align headline and '{first_ad.cta or 'Primary'}' CTA directly with '{req.success_event}' "
                    f"and set clear post-click expectations to keep {req.secondary_metric} {req.secondary_operator} {req.secondary_limit_pct}%."
                ),
                reason="Clearer pre-click qualification improves downstream conversion efficiency once outcomes settle.",
                source_id=first_ad.ad_id,
            )
        )
    else:
        recs.append(
            CreativeRecommendationItem(
                ad_variant_id=None,
                element="launch_creative_pack",
                proposed_change=(
                    f"Launch 2 distinct creative variants (1 short product-demo video + 1 transparent offer carousel) "
                    f"optimized for '{req.success_event}' with explicit qualification copy."
                ),
                reason=(
                    f"Campaign currently has 0 ads configured; launching structured variants establishes a clean baseline "
                    f"under {req.secondary_metric} {req.secondary_operator} {req.secondary_limit_pct}%."
                ),
                source_id="brief",
            )
        )

    return recs[:3]


def _build_default_comparisons(evidence: CaseEvidence, opt: Any) -> list[ComparisonItem]:
    """Build analyzed A/B comparisons plus 1 controlled proposed follow-up experiment."""
    req = evidence.request
    ab_analyses = analyze_ab_tests(evidence) if evidence.ab_tests else []
    comparisons: list[ComparisonItem] = []

    for ab in ab_analyses:
        arm_summaries = [
            f"{arm.arm_id}: spend=${arm.spend_usd}, outcomes={arm.qualifying_outcomes}, "
            f"CPO={'$' + str(arm.cost_per_outcome_usd) if arm.cost_per_outcome_usd is not None else 'N/A'}, "
            f"secondary={str(arm.secondary_rate_pct) + '%' if arm.secondary_rate_pct is not None else arm.secondary_status}"
            for arm in ab.arms
        ]
        comparisons.append(
            ComparisonItem(
                status="analyzed",
                comparison_id=ab.comparison_id,
                arms=[a.arm_id for a in ab.arms],
                varied=sorted({el for a in ab.arms for el in a.changed_elements}) or ["creative_variant"],
                held_fixed=sorted({hf for a in ab.arms for hf in a.held_fixed_notes}) or ["audience_and_placement"],
                finding="; ".join(arm_summaries),
            )
        )

    avail_usd = round(float(opt.unallocated_budget_usd), 2)
    est_cost = round(min(max(40.0, round(req.budget_usd * 0.2, 2)), avail_usd if avail_usd > 0 else 50.0), 2)
    top_scope = (
        opt.allocations[0].scope.scope_id
        if opt.allocations
        else (evidence.scopes[0].scope_id if evidence.scopes else "primary_eligible_scope")
    )
    base_ad = (
        opt.allocations[0].ad_variant_id
        if opt.allocations
        else (evidence.ads[0].ad_id if evidence.ads else "control_ad_v1")
    )
    comparisons.append(
        ComparisonItem(
            status="proposed",
            comparison_id=None,
            arms=[f"{base_ad}_control_hook", f"{base_ad}_challenger_hook"],
            varied=["Opening 3-second hook / headline framing (single isolated variable)"],
            held_fixed=[
                f"Scope ({top_scope})",
                "Audience & placement",
                "Offer, landing page, CTA, and equal 50/50 randomized split spend",
            ],
            decision_rule=(
                f"Promote challenger only if confirmed '{req.success_event}' CPA beats control after full settlement "
                f"while keeping {req.secondary_metric} {req.secondary_operator} {req.secondary_limit_pct}%."
            ),
            estimated_cost_usd=est_cost,
            available_for_test_usd=avail_usd,
            fits_budget=(avail_usd >= est_cost),
        )
    )
    return comparisons


def build_deterministic_fallback_plan(
    evidence: CaseEvidence, error_note: Optional[str] = None
) -> CampaignPlanOutput:
    req = evidence.request
    opt = run_budget_optimization(evidence)
    comparisons = _build_default_comparisons(evidence, opt)
    creative_recs = _build_default_creative_recommendations(evidence, opt)

    refs = [
        EvidenceRefItem(
            source_id=req.case_id,
            detail=f"Budget ${req.budget_usd}, objective={req.objective}, cutoff={req.as_of}",
        ),
        *[
            EvidenceRefItem(
                source_id=a.scope.scope_id,
                detail=f"Allocated ${a.allocation_usd} to {a.ad_variant_id}",
            )
            for a in opt.allocations
        ],
    ]
    alloc_desc = (
        ", ".join(f"{a.ad_variant_id} in {a.scope.scope_id} (${a.allocation_usd})" for a in opt.allocations)
        if opt.allocations
        else "No eligible confirmed placements met all constraints (add or settle historical delivery data first)"
    )
    rationale = (
        f"Deterministic Python allocation as of {req.as_of}: {alloc_desc}. "
        f"Unallocated safe reserve: ${opt.unallocated_budget_usd}."
    )
    if error_note:
        rationale += f" (Note: Deterministic engine used because AI reasoning was unavailable: {error_note})"

    eligible_ids = {s.scope_id for s in evidence.scopes if s.eligible == 1}
    metrics = [d for d in opt.decision_metrics if d.scope.scope_id in eligible_ids] or opt.decision_metrics
    return CampaignPlanOutput(
        case_id=req.case_id,
        allocations_json=opt.allocations,
        unallocated_budget_usd=opt.unallocated_budget_usd,
        decision_metrics_json=metrics,
        creative_recommendations_json=creative_recs,
        comparisons_json=comparisons,
        evidence_refs_json=refs,
        rationale=rationale,
    )


class SaaSAgentToolkit:
    def __init__(
        self,
        evidence: CaseEvidence,
        client: Any,
        model_name: str,
        media_bytes_loader: Optional[MediaBytesLoader] = None,
        api_key_for_redaction: Optional[str] = None,
    ) -> None:
        self.evidence = evidence
        self.client = client
        self.model_name = model_name
        self.media_bytes_loader = media_bytes_loader
        self.api_key_for_redaction = api_key_for_redaction
        self.media_inspections: list[MediaInspectionResult] = []
        self.last_outcome_value_by_ad: Optional[dict[str, float]] = None
        self.last_min_confirmed_outcomes: Optional[int] = None

    def dispatch(
        self,
        tool_name: str,
        arguments: dict[str, Any],
        usage_tracker: TokenUsageSummary,
    ) -> dict[str, Any]:
        try:
            if tool_name == "optimize_budget":
                ov = arguments.get("outcome_value_by_ad")
                mc = arguments.get("min_confirmed_outcomes")
                if ov is not None:
                    self.last_outcome_value_by_ad = ov
                if mc is not None:
                    self.last_min_confirmed_outcomes = mc
                return run_budget_optimization(
                    self.evidence,
                    outcome_value_by_ad=ov,
                    min_confirmed_outcomes=mc,
                    allow_multiple_ads_per_scope=arguments.get("allow_multiple_ads_per_scope", True),
                    require_positive_net_value=arguments.get("require_positive_net_value", True),
                    proposed_test_per_arm_cost_usd=arguments.get("proposed_test_per_arm_cost_usd"),
                    proposed_test_one_time_fee_usd=arguments.get("proposed_test_one_time_fee_usd", 0.0),
                    delivery_days=arguments.get("delivery_days", 0),
                    reporting_window_days=arguments.get("reporting_window_days", 0),
                    result_needed_by=arguments.get("result_needed_by"),
                ).model_dump()
            if tool_name == "analyze_candidates":
                ov = arguments.get("outcome_value_by_ad")
                if ov is not None:
                    self.last_outcome_value_by_ad = ov
                return compare_candidates(
                    self.evidence,
                    outcome_value_by_ad=ov,
                    one_per_scope=arguments.get("one_per_scope", False),
                ).model_dump()
            if tool_name == "evaluate_test_feasibility":
                return evaluate_test_feasibility(**arguments).model_dump()
            if tool_name == "project_reservation_net_value":
                res = project_reservation_net_value(**arguments)
                return res or {"error": "Invalid spend or reservation parameters."}
            if tool_name == "inspect_ad_media":
                if len(self.media_inspections) >= 2:
                    return {"error": "Media inspection cap (2) reached."}
                ad_id = arguments.get("ad_id", "")
                ad = next((a for a in self.evidence.ads if a.ad_id == ad_id), None)
                if ad is None:
                    return {"error": f"ad_id '{ad_id}' not found."}
                res_m = inspect_ad_media(
                    ad=ad,
                    focus_question=arguments.get("focus_question", "Inspect creative details."),
                    client=self.client,
                    media_bytes_loader=self.media_bytes_loader,
                    model_name=self.model_name,
                    api_key_for_redaction=self.api_key_for_redaction,
                )
                self.media_inspections.append(res_m)
                usage_tracker.model_calls += 1
                usage_tracker.input_tokens += res_m.input_tokens
                usage_tracker.output_tokens += res_m.output_tokens
                usage_tracker.total_tokens += res_m.total_tokens
                return res_m.model_dump()
            return {"error": f"Unknown tool: '{tool_name}'"}
        except Exception as exc:
            return {"error": sanitize_secret(str(exc), self.api_key_for_redaction)}


def _build_declarations() -> list[types.FunctionDeclaration]:
    return [
        types.FunctionDeclaration(
            name="optimize_budget",
            description="Run deterministic Python budget optimizer with custom unit values or minimum outcome thresholds.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "outcome_value_by_ad": {"type": "object", "additionalProperties": {"type": "number"}},
                    "min_confirmed_outcomes": {"type": "integer"},
                    "allow_multiple_ads_per_scope": {"type": "boolean"},
                    "require_positive_net_value": {"type": "boolean"},
                    "proposed_test_per_arm_cost_usd": {"type": "number"},
                    "proposed_test_one_time_fee_usd": {"type": "number"},
                    "delivery_days": {"type": "integer"},
                    "reporting_window_days": {"type": "integer"},
                    "result_needed_by": {"type": "string"},
                },
            },
        ),
        types.FunctionDeclaration(
            name="evaluate_test_feasibility",
            description="Calculate 2-arm A/B test cost and calendar settlement feasibility.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "available_budget_usd": {"type": "number"},
                    "per_arm_cost_usd": {"type": "number"},
                    "one_time_fee_usd": {"type": "number"},
                    "delivery_days": {"type": "integer"},
                    "reporting_window_days": {"type": "integer"},
                    "as_of": {"type": "string"},
                    "result_needed_by": {"type": "string"},
                },
                "required": ["available_budget_usd"],
            },
        ),
        types.FunctionDeclaration(
            name="project_reservation_net_value",
            description="Project floored outcomes and net contribution for a fixed reservation block.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "reservation_price_usd": {"type": "number"},
                    "historical_spend_usd": {"type": "number"},
                    "historical_outcomes": {"type": "integer"},
                    "contribution_per_outcome_usd": {"type": "number"},
                    "incentive_cost_usd": {"type": "number"},
                },
                "required": [
                    "reservation_price_usd",
                    "historical_spend_usd",
                    "historical_outcomes",
                    "contribution_per_outcome_usd",
                ],
            },
        ),
        types.FunctionDeclaration(
            name="inspect_ad_media",
            description="Inspect an ad's uploaded image or video file selectively.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "ad_id": {"type": "string"},
                    "focus_question": {"type": "string"},
                },
                "required": ["ad_id", "focus_question"],
            },
        ),
    ]


def _build_compact_context(ev: CaseEvidence) -> dict[str, Any]:
    opt = run_budget_optimization(ev)
    ab_analyses = analyze_ab_tests(ev) if ev.ab_tests else []
    patterns = analyze_delivery_patterns(ev)
    context: dict[str, Any] = {
        "brief": ev.brief.content if ev.brief else None,
        "scopes": [{k: v for k, v in s.model_dump().items() if v is not None} for s in ev.scopes],
        "ads": [
            {
                "ad_id": a.ad_id,
                "ad_source": a.ad_source,
                "brand": a.brand,
                "ad_copy": a.ad_copy,
                "cta": a.cta,
                "media_files": [m.relative_path for m in a.media_files if m.exists],
            }
            for a in ev.ads
        ],
        "active_ad_limits": [l.model_dump() for l in ev.active_ad_limits],
        "upcoming_ad_limits": [l.model_dump() for l in ev.upcoming_ad_limits],
        "deliveries": [
            {
                "delivery_id": d.delivery_id,
                "ad_id": d.ad_id,
                "scope_id": d.scope_id,
                "delivery_date": d.delivery_date,
                "impressions": d.impressions,
                "clicks": d.clicks,
                "spend_usd": d.spend_usd,
                "outcomes": [o.model_dump() for o in d.outcome_reports],
                "secondary": [s.model_dump() for s in d.secondary_reports],
                "funnel": [f.model_dump() for f in d.funnel_reports],
            }
            for d in ev.deliveries
        ],
        "budget_optimization": {
            "allocations": [a.model_dump() for a in opt.allocations],
            "unallocated_budget_usd": opt.unallocated_budget_usd,
            "decision_metrics": [d.to_json_dict() for d in opt.decision_metrics],
            "excluded_candidates": [e.model_dump() for e in opt.excluded_candidates],
        },
        "recommended_media_inspection_ad_ids": [
            a.ad_id for a in ev.ads if should_inspect_media(ev.request.question, a)
        ],
    }
    if ab_analyses:
        context["ab_tests_analysis"] = [a.model_dump() for a in ab_analyses]
    if patterns.video_segments:
        context["video_segments"] = [v.model_dump() for v in patterns.video_segments]
    if patterns.peer_benchmarks:
        context["peer_benchmarks"] = [p.model_dump() for p in patterns.peer_benchmarks]
    return context


def _extract_function_calls(response: Any) -> list[Any]:
    direct = getattr(response, "function_calls", None)
    if direct:
        return list(direct)
    calls: list[Any] = []
    for cand in getattr(response, "candidates", None) or []:
        content = getattr(cand, "content", None)
        for part in getattr(content, "parts", None) or []:
            fc = getattr(part, "function_call", None)
            if fc is not None:
                calls.append(fc)
    return calls


def run_saas_agent(
    evidence: CaseEvidence,
    media_bytes_loader: Optional[MediaBytesLoader] = None,
    api_key_override: Optional[str] = None,
    model_name: str = DEFAULT_AGENT_MODEL,
    client: Any = None,
    max_iterations: int = 6,
) -> AgentRunResult:
    """Run Gemini + Python financial guardrail on preloaded Supabase CaseEvidence."""
    req = evidence.request
    started_at = _utc_now_iso()
    usage = TokenUsageSummary(model=model_name)
    tool_logs: list[ToolCallRecord] = []

    active_key = (api_key_override or os.environ.get("GEMINI_API_KEY", "")).strip()
    if client is None:
        if not active_key:
            fallback = build_deterministic_fallback_plan(
                evidence, error_note="No GEMINI_API_KEY configured."
            )
            return AgentRunResult(
                plan=fallback,
                trace=AgentCaseTrace(
                    case_id=req.case_id,
                    started_at=started_at,
                    finished_at=_utc_now_iso(),
                    model="deterministic-fallback",
                    token_usage=usage,
                    status="fallback",
                    error="No GEMINI_API_KEY configured.",
                ),
            )
        client = genai.Client(api_key=active_key)

    toolkit = SaaSAgentToolkit(
        evidence=evidence,
        client=client,
        model_name=model_name,
        media_bytes_loader=media_bytes_loader,
        api_key_for_redaction=active_key or None,
    )
    compact_ctx = _build_compact_context(evidence)
    config = types.GenerateContentConfig(
        system_instruction=_SYSTEM_INSTRUCTION,
        temperature=0.0,
        tools=[types.Tool(function_declarations=_build_declarations())],
    )
    prompt = (
        f"Analyze decision '{req.case_id}' for campaign '{req.campaign_id}'.\n"
        f"as_of cutoff: {req.as_of} | deadline: {req.decision_deadline}\n"
        f"budget_usd: {req.budget_usd} | objective: {req.objective}\n"
        f"success_event: {req.success_event} | outcome_value_usd: {req.outcome_value_usd} | incentive_cost_usd: {req.incentive_cost_usd}\n"
        f"secondary_metric: {req.secondary_metric} {req.secondary_operator} {req.secondary_limit_pct}%\n"
        f"question: {req.question}\n\n"
        f"Pre-computed Python evidence bundle:\n{json.dumps(compact_ctx, ensure_ascii=False, separators=(',', ':'))}\n\n"
        "Return ONLY the final JSON object."
    )
    contents: list[Any] = [prompt]
    final_text = ""
    iterations = 0

    try:
        for step_idx in range(1, max_iterations + 1):
            iterations = step_idx
            response = _generate_with_retry(client, model_name, contents, config)
            _record_response_usage(usage, response)
            calls = _extract_function_calls(response)
            if not calls:
                final_text = (getattr(response, "text", None) or "").strip()
                break

            candidates = getattr(response, "candidates", None) or []
            if candidates and getattr(candidates[0], "content", None) is not None:
                contents.append(candidates[0].content)

            fn_parts: list[Any] = []
            for fc in calls:
                t_name = getattr(fc, "name", "")
                raw_args = getattr(fc, "args", None) or {}
                args_dict = dict(raw_args) if isinstance(raw_args, dict) else {}
                res_dict = toolkit.dispatch(t_name, args_dict, usage)
                err = res_dict.get("error") if isinstance(res_dict, dict) else None
                tool_logs.append(
                    ToolCallRecord(
                        iteration=step_idx,
                        tool_name=t_name,
                        arguments=args_dict,
                        success=(err is None),
                        result_summary=f"error: {err}" if err else f"keys: {sorted(res_dict.keys())[:6]}",
                        error=err,
                    )
                )
                part_kwargs: dict[str, Any] = {"name": t_name, "response": res_dict}
                if getattr(fc, "id", None) is not None:
                    part_kwargs["id"] = fc.id
                fn_parts.append(types.Part.from_function_response(**part_kwargs))
            contents.append(types.Content(role="user", parts=fn_parts))
        else:
            raise RuntimeError(f"Exceeded max_iterations ({max_iterations}).")

        try:
            plan = CampaignPlanOutput.model_validate(_extract_json_object(final_text))
        except Exception as parse_exc:
            repair_resp = _generate_with_retry(
                client,
                model_name,
                [
                    *contents,
                    f"Fix validation error and return valid JSON only: {parse_exc}\n{final_text}",
                ],
                types.GenerateContentConfig(
                    system_instruction=_SYSTEM_INSTRUCTION,
                    temperature=0.0,
                    response_mime_type="application/json",
                ),
            )
            _record_response_usage(usage, repair_resp)
            plan = CampaignPlanOutput.model_validate(
                _extract_json_object(getattr(repair_resp, "text", None) or "")
            )

        opt_m = run_budget_optimization(
            evidence,
            outcome_value_by_ad=toolkit.last_outcome_value_by_ad,
            min_confirmed_outcomes=toolkit.last_min_confirmed_outcomes,
        )
        if not plan.decision_metrics_json:
            elig_ids = {s.scope_id for s in evidence.scopes if s.eligible == 1}
            elig_m = [dm for dm in opt_m.decision_metrics if dm.scope.scope_id in elig_ids]
            plan = plan.model_copy(
                update={"decision_metrics_json": elig_m or opt_m.decision_metrics}
            )

        plan, violations = enforce_financial_constraints(
            plan,
            evidence,
            outcome_value_by_ad=toolkit.last_outcome_value_by_ad,
            min_confirmed_outcomes=toolkit.last_min_confirmed_outcomes,
        )

        # Ensure creative recommendations and A/B comparisons are never empty for SaaS users
        updates: dict[str, Any] = {}
        if not plan.creative_recommendations_json:
            updates["creative_recommendations_json"] = _build_default_creative_recommendations(
                evidence, opt_m
            )
        if not plan.comparisons_json:
            updates["comparisons_json"] = _build_default_comparisons(evidence, opt_m)
        elif not any(c.status == "proposed" for c in plan.comparisons_json):
            default_cmps = _build_default_comparisons(evidence, opt_m)
            proposed_only = [c for c in default_cmps if c.status == "proposed"]
            updates["comparisons_json"] = [*plan.comparisons_json, *proposed_only]
        if not plan.evidence_refs_json:
            updates["evidence_refs_json"] = [
                EvidenceRefItem(
                    source_id=req.case_id,
                    detail=f"Evaluated budget ${req.budget_usd} under as_of={req.as_of}",
                )
            ]
        if updates:
            plan = plan.model_copy(update=updates)
        return AgentRunResult(
            plan=plan,
            trace=AgentCaseTrace(
                case_id=req.case_id,
                started_at=started_at,
                finished_at=_utc_now_iso(),
                model=model_name,
                iterations=iterations,
                tool_calls=tool_logs,
                media_inspections=toolkit.media_inspections,
                token_usage=usage,
                constraint_violations_corrected=violations,
                status="success",
            ),
        )
    except Exception as exc:
        err = sanitize_secret(str(exc), active_key or None)
        fallback = build_deterministic_fallback_plan(evidence, error_note=err)
        return AgentRunResult(
            plan=fallback,
            trace=AgentCaseTrace(
                case_id=req.case_id,
                started_at=started_at,
                finished_at=_utc_now_iso(),
                model=model_name,
                iterations=iterations,
                tool_calls=tool_logs,
                media_inspections=toolkit.media_inspections,
                token_usage=usage,
                status="fallback",
                error=err,
            ),
        )
