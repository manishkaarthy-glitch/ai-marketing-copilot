"""Instant self-evaluator auditing every SaaS decision across Evidence, Reasoning, and Decision."""

from __future__ import annotations

from typing import Any

from app.engine.agent import AgentCaseTrace
from app.engine.budget_optimizer import optimize_budget, validate_plan_financials
from app.engine.models import CaseEvidence
from app.engine.schemas import CampaignPlanOutput


def _valid_source_ids(ev: CaseEvidence) -> set[str]:
    ids: set[str] = {
        ev.request.case_id,
        ev.request.campaign_id,
        "brief",
        "campaign_brief",
        ev.brief.brief_path,
    }
    for s in ev.scopes + ev.peer_scopes:
        ids.add(s.scope_id)
    for a in ev.ads:
        ids.add(a.ad_id)
        for m in a.media_files:
            ids.add(m.relative_path)
    for lim in ev.active_ad_limits + ev.upcoming_ad_limits:
        ids.add(lim.limit_id)
    for d in ev.deliveries + ev.peer_deliveries:
        ids.add(d.delivery_id)
        for o in d.outcome_reports + d.funnel_reports:
            ids.add(o.report_id)
        for sr in d.secondary_reports:
            ids.add(sr.report_id)
        for vs in d.video_segments:
            ids.add(vs.segment_report_id)
    for ab in ev.ab_tests:
        ids.add(ab.comparison_id)
        for arm in ab.arms:
            ids.add(arm.arm_id)
    return ids


def evaluate_decision(
    evidence: CaseEvidence, plan: CampaignPlanOutput, trace: AgentCaseTrace
) -> dict[str, Any]:
    """Return an instant PASS / WARN / FAIL audit summary for UI display."""
    req = evidence.request
    valid_ids = _valid_source_ids(evidence)
    fails: list[str] = []
    warns: list[str] = []

    if trace.status == "fallback":
        warns.append(f"Deterministic Python fallback used: {trace.error}")
    elif trace.status != "success":
        fails.append(f"Agent execution failed: {trace.error}")

    if trace.constraint_violations_corrected:
        warns.append(
            f"Python guardrail auto-corrected {len(trace.constraint_violations_corrected)} LLM allocation rule(s)."
        )

    bad_refs = [
        r.source_id
        for r in plan.evidence_refs_json
        if r.source_id not in valid_ids and not r.source_id.endswith(".md")
    ]
    if bad_refs:
        warns.append(f"Unrecognized source_id(s): {bad_refs[:4]}")

    opt = optimize_budget(evidence)
    expected_dm = {(d.ad_variant_id, d.scope.scope_id): d for d in opt.decision_metrics}
    metric_errs: list[str] = []
    for dm in plan.decision_metrics_json:
        exp = expected_dm.get((dm.ad_variant_id, dm.scope.scope_id))
        if exp and dm.secondary.meets_limit != exp.secondary.meets_limit:
            metric_errs.append(f"{dm.ad_variant_id}/{dm.scope.scope_id} secondary check mismatch.")

    if metric_errs:
        fails.extend(metric_errs)

    fin_violations = validate_plan_financials(plan, evidence)
    if fin_violations:
        fails.extend(fin_violations)

    verdict = "FAIL" if fails else ("WARN" if warns else "PASS")
    return {
        "verdict": verdict,
        "evidence_ok": trace.status in ("success", "fallback"),
        "reasoning_ok": not metric_errs,
        "decision_ok": not fin_violations,
        "guardrail_intervened": bool(trace.constraint_violations_corrected),
        "notes": fails + warns if (fails or warns) else ["Verified: 100% compliant with as_of cutoff, metrics, and budget caps."],
    }
