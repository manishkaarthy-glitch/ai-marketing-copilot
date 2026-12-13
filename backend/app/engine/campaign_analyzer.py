"""Deterministic campaign performance, A/B comparison, and pattern analysis tools."""

from __future__ import annotations

import math
from datetime import date, timedelta
from typing import Literal, Optional

from pydantic import BaseModel, Field

from app.engine.models import (
    CandidateSummary,
    CaseEvidence,
    DeliveryEvidence,
    MarketingRequest,
    ReportStatus,
    evaluate_secondary_limit,
)

ReadinessStatus = Literal[
    "eligible_and_passing",
    "failing_secondary",
    "pending_secondary",
    "pending_outcome",
    "unavailable_metrics",
    "ineligible_scope",
    "zero_spend_cap",
]

_CONTAMINATION_MARKERS = (
    "cannot be joined",
    "automatic audience expansion",
    "never used the first-install",
    "cannot clear household overlap",
    "contains repeat shoppers",
    "no cross-list",
    "do not share the first-install",
    "still open at the booking cutoff",
)


class CandidatePerformance(BaseModel):
    ad_id: str
    scope_id: str
    eligible: bool
    readiness: ReadinessStatus
    delivery_ids: list[str] = Field(default_factory=list)
    spend_usd: float
    qualifying_outcomes: Optional[int] = None
    qualifying_outcome_status: ReportStatus
    outcomes_per_dollar: Optional[float] = None
    outcomes_per_100_usd: Optional[float] = None
    cost_per_outcome_usd: Optional[float] = None
    cost_per_outcome_status: ReportStatus
    net_value_usd: Optional[float] = None
    net_value_status: ReportStatus
    net_contribution_per_dollar: Optional[float] = None
    primary_metric_name: str
    primary_metric_value: Optional[float] = None
    primary_metric_unit: str
    primary_metric_status: ReportStatus
    secondary_metric_name: str
    secondary_numerator: Optional[int] = None
    secondary_denominator: Optional[int] = None
    secondary_rate_pct: Optional[float] = None
    secondary_status: ReportStatus
    secondary_operator: str
    secondary_limit_pct: float
    meets_secondary_limit: Optional[bool] = None
    max_tolerable_bad_events: Optional[int] = None
    remaining_bad_event_headroom: Optional[int] = None
    scope_max_spend_usd: Optional[float] = None
    ad_max_spend_usd: Optional[float] = None
    effective_max_spend_usd: Optional[float] = None
    remaining_capacity: Optional[int] = None
    active_limit_id: Optional[str] = None


class PlannedAllocation(BaseModel):
    ad_id: str
    scope_id: str
    allocation_usd: float


class PendingChallenger(BaseModel):
    ad_id: str
    scope_id: str
    primary_metric_value: Optional[float] = None
    secondary_status: ReportStatus
    would_beat_best_winner_if_cleared: Optional[bool] = None
    reason: str


class CandidateComparisonReport(BaseModel):
    case_id: str
    objective: str
    budget_usd: float
    candidates: list[CandidatePerformance] = Field(default_factory=list)
    ranked_bookable_winners: list[CandidatePerformance] = Field(default_factory=list)
    failing_secondary: list[CandidatePerformance] = Field(default_factory=list)
    pending_or_incomplete: list[CandidatePerformance] = Field(default_factory=list)
    ineligible_or_zero_cap: list[CandidatePerformance] = Field(default_factory=list)
    pending_challengers: list[PendingChallenger] = Field(default_factory=list)
    suggested_allocations: list[PlannedAllocation] = Field(default_factory=list)
    suggested_unallocated_budget_usd: float = 0.0


class ArmPerformance(BaseModel):
    arm_id: str
    ad_ids: list[str] = Field(default_factory=list)
    scope_ids: list[str] = Field(default_factory=list)
    delivery_ids: list[str] = Field(default_factory=list)
    poolable: bool
    pooling_notes: list[str] = Field(default_factory=list)
    changed_elements: list[str] = Field(default_factory=list)
    held_fixed_notes: list[str] = Field(default_factory=list)
    spend_usd: float
    impressions: int
    clicks: int
    ctr_pct: Optional[float] = None
    qualifying_outcomes: Optional[int] = None
    outcome_status: ReportStatus
    cost_per_outcome_usd: Optional[float] = None
    secondary_numerator: Optional[int] = None
    secondary_denominator: Optional[int] = None
    secondary_rate_pct: Optional[float] = None
    secondary_status: ReportStatus
    meets_secondary_limit: Optional[bool] = None


class ABTestAnalysis(BaseModel):
    comparison_id: str
    arms: list[ArmPerformance] = Field(default_factory=list)
    all_arms_poolable: bool
    isolates_single_change: bool
    passing_arm_ids: list[str] = Field(default_factory=list)
    pending_arm_ids: list[str] = Field(default_factory=list)
    best_passing_arm_id: Optional[str] = None
    outcome_lift_pct: Optional[float] = None
    cpo_diff_usd: Optional[float] = None


class FunnelDiscrepancy(BaseModel):
    delivery_id: str
    ad_id: str
    scope_id: str
    clicks: int
    funnel_events: dict[str, Optional[int]] = Field(default_factory=dict)
    qualifying_outcomes: Optional[int] = None
    qualifying_outcome_status: ReportStatus
    click_to_outcome_pct: Optional[float] = None


class VideoSegmentInsight(BaseModel):
    segment_report_id: str
    delivery_id: str
    ad_id: str
    segment_start_ms: int
    segment_end_ms: int
    timestamp_label: str
    playbacks_at_start: int
    playbacks_at_end: int
    retention_pct: Optional[float] = None
    cta_clicks: Optional[int] = None
    cta_clicks_per_100_starts: Optional[float] = None


class PeerBenchmark(BaseModel):
    ad_id: str
    brand: str
    delivery_id: str
    scope_id: str
    country: str
    region: Optional[str] = None
    audience: str
    platform: str
    channel: str
    spend_usd: float
    qualifying_outcomes: Optional[int] = None
    outcome_status: ReportStatus
    cost_per_outcome_usd: Optional[float] = None
    secondary_rate_pct: Optional[float] = None
    secondary_status: ReportStatus


class HistoricalPatternSummary(BaseModel):
    case_id: str
    funnel_discrepancies: list[FunnelDiscrepancy] = Field(default_factory=list)
    video_segments: list[VideoSegmentInsight] = Field(default_factory=list)
    best_cta_video_segment: Optional[VideoSegmentInsight] = None
    peer_benchmarks: list[PeerBenchmark] = Field(default_factory=list)
    eligible_scope_count: int = 0
    ineligible_scope_count: int = 0


class TestFeasibility(BaseModel):
    per_arm_cost_usd: Optional[float] = None
    one_time_fee_usd: float = 0.0
    estimated_cost_usd: Optional[float] = None
    available_for_test_usd: float
    budget_delta_usd: Optional[float] = None
    fits_budget: Optional[bool] = None
    total_required_days: int = 0
    earliest_settle_date: Optional[str] = None
    result_needed_by: Optional[str] = None
    fits_deadline: Optional[bool] = None


def _format_ms_range(start_ms: int, end_ms: int) -> str:
    def _fmt(ms: int) -> str:
        mins, secs = divmod(ms // 1000, 60)
        return f"{mins:02d}:{secs:02d}"

    return f"{_fmt(start_ms)}–{_fmt(end_ms)}"


def _compute_bad_event_headroom(
    numerator: Optional[int],
    denominator: Optional[int],
    operator: str,
    limit_pct: float,
) -> tuple[Optional[int], Optional[int]]:
    if numerator is None or denominator is None or denominator <= 0:
        return None, None
    if operator == "<=":
        max_bad = math.floor(denominator * (limit_pct / 100.0) + 1e-9)
        return max_bad, max_bad - numerator
    if operator == "<":
        raw = denominator * (limit_pct / 100.0)
        max_bad = math.ceil(raw) - 1 if raw > 0 else -1
        return max_bad, max_bad - numerator
    return None, None


def evaluate_candidate_performance(
    summary: CandidateSummary,
    request: MarketingRequest,
    outcome_value_usd: Optional[float] = None,
    incentive_cost_usd: Optional[float] = None,
) -> CandidatePerformance:
    spend = round(summary.total_spend_usd, 2)
    outcomes = summary.qualifying_outcomes
    out_status = summary.qualifying_outcome_status

    outcomes_per_dollar: Optional[float] = None
    outcomes_per_100: Optional[float] = None
    if out_status == "confirmed" and outcomes is not None and spend > 0:
        outcomes_per_dollar = round(outcomes / spend, 4)
        outcomes_per_100 = round(100.0 * outcomes / spend, 2)

    eff_value = outcome_value_usd if outcome_value_usd is not None else request.outcome_value_usd
    eff_incentive = (
        incentive_cost_usd
        if incentive_cost_usd is not None
        else (request.incentive_cost_usd or 0.0)
    )

    net_value: Optional[float] = None
    net_status: ReportStatus = "unavailable"
    net_per_dollar: Optional[float] = None
    if out_status == "pending":
        net_status = "pending"
    elif out_status == "confirmed" and outcomes is not None and eff_value is not None:
        net_value = round(outcomes * (eff_value - eff_incentive) - spend, 2)
        net_status = "confirmed"
        if spend > 0:
            net_per_dollar = round(net_value / spend, 4)

    if request.objective == "cost_per_outcome":
        p_name, p_val, p_unit, p_status = (
            "cost_per_outcome",
            summary.cost_per_outcome_usd,
            "USD",
            summary.cost_per_outcome_status,
        )
    elif request.objective == "max_confirmed_outcomes":
        p_name, p_val, p_unit, p_status = (
            "max_confirmed_outcomes",
            float(outcomes) if outcomes is not None else None,
            "count",
            out_status,
        )
    elif request.objective == "net_value":
        p_name, p_val, p_unit, p_status = "net_value", net_value, "USD", net_status
    else:
        raise ValueError(f"Unsupported objective: {request.objective}")

    max_bad, bad_headroom = _compute_bad_event_headroom(
        summary.secondary_numerator,
        summary.secondary_denominator,
        request.secondary_operator,
        request.secondary_limit_pct,
    )

    if not summary.eligible:
        readiness: ReadinessStatus = "ineligible_scope"
    elif summary.effective_max_spend_usd is not None and summary.effective_max_spend_usd <= 0:
        readiness = "zero_spend_cap"
    elif summary.remaining_capacity is not None and summary.remaining_capacity <= 0:
        readiness = "zero_spend_cap"
    elif summary.secondary_status == "pending":
        readiness = "pending_secondary"
    elif p_status == "pending":
        readiness = "pending_outcome"
    elif summary.secondary_status == "unavailable" or p_status == "unavailable":
        readiness = "unavailable_metrics"
    elif summary.meets_secondary_limit is False:
        readiness = "failing_secondary"
    else:
        readiness = "eligible_and_passing"

    return CandidatePerformance(
        ad_id=summary.ad_id,
        scope_id=summary.scope_id,
        eligible=summary.eligible,
        readiness=readiness,
        delivery_ids=list(summary.delivery_ids),
        spend_usd=spend,
        qualifying_outcomes=outcomes,
        qualifying_outcome_status=out_status,
        outcomes_per_dollar=outcomes_per_dollar,
        outcomes_per_100_usd=outcomes_per_100,
        cost_per_outcome_usd=summary.cost_per_outcome_usd,
        cost_per_outcome_status=summary.cost_per_outcome_status,
        net_value_usd=net_value,
        net_value_status=net_status,
        net_contribution_per_dollar=net_per_dollar,
        primary_metric_name=p_name,
        primary_metric_value=p_val,
        primary_metric_unit=p_unit,
        primary_metric_status=p_status,
        secondary_metric_name=request.secondary_metric,
        secondary_numerator=summary.secondary_numerator,
        secondary_denominator=summary.secondary_denominator,
        secondary_rate_pct=summary.secondary_rate_pct,
        secondary_status=summary.secondary_status,
        secondary_operator=request.secondary_operator,
        secondary_limit_pct=request.secondary_limit_pct,
        meets_secondary_limit=summary.meets_secondary_limit,
        max_tolerable_bad_events=max_bad,
        remaining_bad_event_headroom=bad_headroom,
        scope_max_spend_usd=summary.scope_max_spend_usd,
        ad_max_spend_usd=summary.ad_max_spend_usd,
        effective_max_spend_usd=summary.effective_max_spend_usd,
        remaining_capacity=summary.remaining_capacity,
        active_limit_id=summary.active_limit_id,
    )


def _rank_key(cand: CandidatePerformance, objective: str) -> tuple[float, ...]:
    sec_tie = (
        cand.secondary_rate_pct
        if cand.secondary_operator in ("<=", "<")
        else -(cand.secondary_rate_pct or 0.0)
    )
    if objective == "cost_per_outcome":
        return (
            cand.cost_per_outcome_usd if cand.cost_per_outcome_usd is not None else float("inf"),
            -(cand.qualifying_outcomes or 0),
            sec_tie if sec_tie is not None else float("inf"),
        )
    if objective == "max_confirmed_outcomes":
        return (
            -(cand.qualifying_outcomes or 0),
            cand.cost_per_outcome_usd if cand.cost_per_outcome_usd is not None else float("inf"),
            sec_tie if sec_tie is not None else float("inf"),
        )
    return (
        -(cand.net_contribution_per_dollar or float("-inf")),
        -(cand.net_value_usd or float("-inf")),
        sec_tie if sec_tie is not None else float("inf"),
    )


def compute_constrained_allocation(
    ranked_winners: list[CandidatePerformance],
    budget_usd: float,
    one_per_scope: bool = False,
) -> tuple[list[PlannedAllocation], float]:
    if budget_usd <= 0 or not ranked_winners:
        return [], round(max(0.0, budget_usd), 2)

    remaining_budget = round(budget_usd, 2)
    scope_used: dict[str, float] = {}
    allocations: list[PlannedAllocation] = []
    chosen_scopes: set[str] = set()

    for cand in ranked_winners:
        if remaining_budget <= 0:
            break
        if one_per_scope and cand.scope_id in chosen_scopes:
            continue
        scope_cap = cand.scope_max_spend_usd
        scope_room = (
            max(0.0, round(scope_cap - scope_used.get(cand.scope_id, 0.0), 2))
            if scope_cap is not None
            else remaining_budget
        )
        ad_room = cand.ad_max_spend_usd if cand.ad_max_spend_usd is not None else remaining_budget
        max_alloc = min(remaining_budget, scope_room, ad_room)
        if max_alloc <= 0:
            continue
        alloc_amt = round(max_alloc, 2)
        allocations.append(
            PlannedAllocation(ad_id=cand.ad_id, scope_id=cand.scope_id, allocation_usd=alloc_amt)
        )
        scope_used[cand.scope_id] = round(scope_used.get(cand.scope_id, 0.0) + alloc_amt, 2)
        chosen_scopes.add(cand.scope_id)
        remaining_budget = round(remaining_budget - alloc_amt, 2)

    return allocations, remaining_budget


def compare_candidates(
    case_evidence: CaseEvidence,
    outcome_value_by_ad: Optional[dict[str, float]] = None,
    one_per_scope: bool = False,
) -> CandidateComparisonReport:
    req = case_evidence.request
    per_ad_values = outcome_value_by_ad or {}
    evaluated = [
        evaluate_candidate_performance(s, req, outcome_value_usd=per_ad_values.get(s.ad_id))
        for s in case_evidence.candidate_summaries
    ]
    winners = sorted(
        [c for c in evaluated if c.readiness == "eligible_and_passing"],
        key=lambda c: _rank_key(c, req.objective),
    )
    failing = [c for c in evaluated if c.readiness == "failing_secondary"]
    pending = [
        c
        for c in evaluated
        if c.readiness in ("pending_secondary", "pending_outcome", "unavailable_metrics")
    ]
    ineligible = [
        c for c in evaluated if c.readiness in ("ineligible_scope", "zero_spend_cap")
    ]

    challengers: list[PendingChallenger] = []
    best_by_scope: dict[str, CandidatePerformance] = {}
    for w in winners:
        best_by_scope.setdefault(w.scope_id, w)

    for p in pending:
        if p.readiness not in ("pending_secondary", "pending_outcome"):
            continue
        incumbent = best_by_scope.get(p.scope_id)
        would_beat: Optional[bool] = None
        if incumbent is None:
            reason = f"No confirmed winner in {p.scope_id}; pending {p.readiness}."
        elif p.primary_metric_status == "confirmed" and p.primary_metric_value is not None:
            would_beat = _rank_key(p, req.objective) < _rank_key(incumbent, req.objective)
            cmp_word = "beat" if would_beat else "not beat"
            reason = (
                f"Pending {p.ad_id} ({p.primary_metric_value}) would {cmp_word} "
                f"confirmed {incumbent.ad_id} ({incumbent.primary_metric_value}) in {p.scope_id}."
            )
        else:
            reason = f"{p.ad_id} primary metric is {p.primary_metric_status}."
        challengers.append(
            PendingChallenger(
                ad_id=p.ad_id,
                scope_id=p.scope_id,
                primary_metric_value=p.primary_metric_value,
                secondary_status=p.secondary_status,
                would_beat_best_winner_if_cleared=would_beat,
                reason=reason,
            )
        )

    allocations, unallocated = compute_constrained_allocation(
        winners, req.budget_usd, one_per_scope=one_per_scope
    )
    return CandidateComparisonReport(
        case_id=req.case_id,
        objective=req.objective,
        budget_usd=req.budget_usd,
        candidates=evaluated,
        ranked_bookable_winners=winners,
        failing_secondary=failing,
        pending_or_incomplete=pending,
        ineligible_or_zero_cap=ineligible,
        pending_challengers=challengers,
        suggested_allocations=allocations,
        suggested_unallocated_budget_usd=unallocated,
    )


def _is_arm_poolable(assignment_methods: list[str]) -> tuple[bool, list[str]]:
    notes: list[str] = []
    poolable = True
    for text in assignment_methods:
        lower = text.lower()
        for marker in _CONTAMINATION_MARKERS:
            if marker in lower:
                poolable = False
                notes.append(f"Non-poolable warning matched: '{marker}'")
    return poolable, list(dict.fromkeys(notes))


def _aggregate_deliveries(deliveries: list[DeliveryEvidence], request: MarketingRequest) -> dict:
    spend = round(sum(d.spend_usd for d in deliveries), 2)
    impressions = sum(d.impressions for d in deliveries)
    clicks = sum(d.clicks for d in deliveries)
    ctr_pct = round(100.0 * clicks / impressions, 2) if impressions > 0 else None

    matching_out = [o for d in deliveries for o in d.outcome_reports if o.matches_success_event]
    if not matching_out:
        outcomes, out_status = None, "unavailable"
    elif any(o.status == "pending" for o in matching_out):
        outcomes, out_status = None, "pending"
    else:
        outcomes = sum(o.count or 0 for o in matching_out)
        out_status = "confirmed"

    cpo = (
        round(spend / outcomes, 2)
        if out_status == "confirmed" and outcomes is not None and outcomes > 0
        else None
    )

    matching_sec = [
        s for d in deliveries for s in d.secondary_reports if s.matches_secondary_metric
    ]
    if not matching_sec:
        sec_num, sec_den, sec_rate, sec_status = None, None, None, "unavailable"
    elif any(s.status == "pending" for s in matching_sec):
        sec_num, sec_den, sec_rate, sec_status = None, None, None, "pending"
    elif any(s.status == "unavailable" for s in matching_sec):
        sec_num, sec_den, sec_rate, sec_status = None, None, None, "unavailable"
    else:
        sec_num = sum(s.numerator or 0 for s in matching_sec)
        sec_den = sum(s.denominator or 0 for s in matching_sec)
        if sec_den > 0:
            sec_rate = round(100.0 * sec_num / sec_den, 2)
            sec_status = "confirmed"
        else:
            sec_rate, sec_status = None, "unavailable"

    meets = evaluate_secondary_limit(
        sec_rate, request.secondary_operator, request.secondary_limit_pct
    )
    return {
        "spend_usd": spend,
        "impressions": impressions,
        "clicks": clicks,
        "ctr_pct": ctr_pct,
        "qualifying_outcomes": outcomes,
        "outcome_status": out_status,
        "cost_per_outcome_usd": cpo,
        "secondary_numerator": sec_num,
        "secondary_denominator": sec_den,
        "secondary_rate_pct": sec_rate,
        "secondary_status": sec_status,
        "meets_secondary_limit": meets,
    }


def analyze_ab_tests(case_evidence: CaseEvidence) -> list[ABTestAnalysis]:
    del_by_id = {d.delivery_id: d for d in case_evidence.deliveries}
    req = case_evidence.request
    analyses: list[ABTestAnalysis] = []

    for test in case_evidence.ab_tests:
        arm_perfs: list[ArmPerformance] = []
        all_changed: set[str] = set()
        for arm in test.arms:
            arm_dels = [del_by_id[did] for did in arm.delivery_ids if did in del_by_id]
            poolable, notes = _is_arm_poolable(arm.assignment_methods)
            agg = _aggregate_deliveries(arm_dels, req)
            for ce in arm.changed_elements:
                all_changed.add(ce.strip().lower())
            arm_perfs.append(
                ArmPerformance(
                    arm_id=arm.arm_id,
                    ad_ids=sorted({d.ad_id for d in arm_dels}),
                    scope_ids=sorted({d.scope_id for d in arm_dels}),
                    delivery_ids=list(arm.delivery_ids),
                    poolable=poolable,
                    pooling_notes=notes,
                    changed_elements=arm.changed_elements,
                    held_fixed_notes=arm.held_fixed_notes,
                    **agg,
                )
            )

        passing = [
            a.arm_id
            for a in arm_perfs
            if a.poolable and a.meets_secondary_limit is True and a.outcome_status == "confirmed"
        ]
        pending = [
            a.arm_id
            for a in arm_perfs
            if a.outcome_status == "pending" or a.secondary_status == "pending"
        ]

        best_arm_id: Optional[str] = None
        if passing:
            passing_arms = [a for a in arm_perfs if a.arm_id in passing]
            if req.objective == "max_confirmed_outcomes":
                passing_arms.sort(
                    key=lambda a: (-(a.qualifying_outcomes or 0), a.cost_per_outcome_usd or float("inf"))
                )
            else:
                passing_arms.sort(
                    key=lambda a: (a.cost_per_outcome_usd or float("inf"), -(a.qualifying_outcomes or 0))
                )
            best_arm_id = passing_arms[0].arm_id

        lift_pct: Optional[float] = None
        cpo_diff: Optional[float] = None
        if len(arm_perfs) == 2 and all(a.poolable for a in arm_perfs):
            a1, a2 = arm_perfs[0], arm_perfs[1]
            if a1.qualifying_outcomes and a2.qualifying_outcomes is not None:
                lift_pct = round(
                    100.0 * (a2.qualifying_outcomes - a1.qualifying_outcomes) / a1.qualifying_outcomes,
                    2,
                )
            if a1.cost_per_outcome_usd is not None and a2.cost_per_outcome_usd is not None:
                cpo_diff = round(a2.cost_per_outcome_usd - a1.cost_per_outcome_usd, 2)

        single_change = len(all_changed) <= 2 and not any(
            "," in c or " and " in c or "both" in c for c in all_changed
        )
        analyses.append(
            ABTestAnalysis(
                comparison_id=test.comparison_id,
                arms=arm_perfs,
                all_arms_poolable=all(a.poolable for a in arm_perfs),
                isolates_single_change=single_change,
                passing_arm_ids=passing,
                pending_arm_ids=pending,
                best_passing_arm_id=best_arm_id,
                outcome_lift_pct=lift_pct,
                cpo_diff_usd=cpo_diff,
            )
        )
    return analyses


def analyze_delivery_patterns(case_evidence: CaseEvidence) -> HistoricalPatternSummary:
    req = case_evidence.request
    ad_by_id = {a.ad_id: a for a in case_evidence.ads}
    peer_scope_by_id = {s.scope_id: s for s in case_evidence.peer_scopes}

    funnel_list: list[FunnelDiscrepancy] = []
    video_insights: list[VideoSegmentInsight] = []

    for d in case_evidence.deliveries:
        matching_out = [o for o in d.outcome_reports if o.matches_success_event]
        if not matching_out:
            q_out, q_status = None, "unavailable"
        elif any(o.status == "pending" for o in matching_out):
            q_out, q_status = None, "pending"
        else:
            q_out = sum(o.count or 0 for o in matching_out)
            q_status = "confirmed"

        c2o = (
            round(100.0 * q_out / d.clicks, 2)
            if q_status == "confirmed" and q_out is not None and d.clicks > 0
            else None
        )
        funnel_map = {f.event: f.count for f in d.funnel_reports}
        if funnel_map or d.clicks > 0:
            funnel_list.append(
                FunnelDiscrepancy(
                    delivery_id=d.delivery_id,
                    ad_id=d.ad_id,
                    scope_id=d.scope_id,
                    clicks=d.clicks,
                    funnel_events=funnel_map,
                    qualifying_outcomes=q_out,
                    qualifying_outcome_status=q_status,
                    click_to_outcome_pct=c2o,
                )
            )
        for seg in d.video_segments:
            retention = (
                round(100.0 * seg.playbacks_at_end / seg.playbacks_at_start, 2)
                if seg.playbacks_at_start > 0
                else None
            )
            cta_rate = (
                round(100.0 * seg.cta_clicks / seg.playbacks_at_start, 2)
                if seg.cta_clicks is not None and seg.playbacks_at_start > 0
                else None
            )
            video_insights.append(
                VideoSegmentInsight(
                    segment_report_id=seg.segment_report_id,
                    delivery_id=d.delivery_id,
                    ad_id=d.ad_id,
                    segment_start_ms=seg.segment_start_ms,
                    segment_end_ms=seg.segment_end_ms,
                    timestamp_label=_format_ms_range(seg.segment_start_ms, seg.segment_end_ms),
                    playbacks_at_start=seg.playbacks_at_start,
                    playbacks_at_end=seg.playbacks_at_end,
                    retention_pct=retention,
                    cta_clicks=seg.cta_clicks,
                    cta_clicks_per_100_starts=cta_rate,
                )
            )

    cta_candidates = [v for v in video_insights if v.cta_clicks_per_100_starts is not None]
    best_seg = (
        max(cta_candidates, key=lambda v: (v.cta_clicks_per_100_starts or -1.0, v.cta_clicks or 0))
        if cta_candidates
        else None
    )

    peer_benchmarks: list[PeerBenchmark] = []
    for pd in case_evidence.peer_deliveries:
        ad = ad_by_id.get(pd.ad_id)
        sc = peer_scope_by_id.get(pd.scope_id)
        if ad is None or sc is None:
            continue
        agg = _aggregate_deliveries([pd], req)
        peer_benchmarks.append(
            PeerBenchmark(
                ad_id=pd.ad_id,
                brand=ad.brand,
                delivery_id=pd.delivery_id,
                scope_id=pd.scope_id,
                country=sc.country,
                region=sc.region,
                audience=sc.audience,
                platform=sc.platform,
                channel=sc.channel,
                spend_usd=agg["spend_usd"],
                qualifying_outcomes=agg["qualifying_outcomes"],
                outcome_status=agg["outcome_status"],
                cost_per_outcome_usd=agg["cost_per_outcome_usd"],
                secondary_rate_pct=agg["secondary_rate_pct"],
                secondary_status=agg["secondary_status"],
            )
        )

    return HistoricalPatternSummary(
        case_id=req.case_id,
        funnel_discrepancies=funnel_list,
        video_segments=video_insights,
        best_cta_video_segment=best_seg,
        peer_benchmarks=peer_benchmarks,
        eligible_scope_count=sum(1 for s in case_evidence.scopes if s.eligible == 1),
        ineligible_scope_count=sum(1 for s in case_evidence.scopes if s.eligible == 0),
    )


def evaluate_test_feasibility(
    available_budget_usd: float,
    per_arm_cost_usd: Optional[float] = None,
    one_time_fee_usd: float = 0.0,
    delivery_days: int = 0,
    reporting_window_days: int = 0,
    as_of: Optional[str] = None,
    result_needed_by: Optional[str] = None,
) -> TestFeasibility:
    est_cost: Optional[float] = None
    delta: Optional[float] = None
    fits_budget: Optional[bool] = None
    if per_arm_cost_usd is not None:
        est_cost = round(2.0 * per_arm_cost_usd + one_time_fee_usd, 2)
        delta = round(available_budget_usd - est_cost, 2)
        fits_budget = delta >= 0

    total_days = max(0, delivery_days) + max(0, reporting_window_days)
    earliest_settle: Optional[str] = None
    fits_deadline: Optional[bool] = None
    if as_of is not None:
        settle_dt = date.fromisoformat(as_of) + timedelta(days=total_days)
        earliest_settle = settle_dt.isoformat()
        if result_needed_by is not None:
            fits_deadline = earliest_settle <= result_needed_by

    return TestFeasibility(
        per_arm_cost_usd=per_arm_cost_usd,
        one_time_fee_usd=one_time_fee_usd,
        estimated_cost_usd=est_cost,
        available_for_test_usd=round(available_budget_usd, 2),
        budget_delta_usd=delta,
        fits_budget=fits_budget,
        total_required_days=total_days,
        earliest_settle_date=earliest_settle,
        result_needed_by=result_needed_by,
        fits_deadline=fits_deadline,
    )


def project_reservation_net_value(
    reservation_price_usd: float,
    historical_spend_usd: float,
    historical_outcomes: int,
    contribution_per_outcome_usd: float,
    incentive_cost_usd: float = 0.0,
) -> Optional[dict[str, float | int]]:
    if historical_spend_usd <= 0 or reservation_price_usd < 0:
        return None
    projected_outcomes = math.floor(
        reservation_price_usd * (historical_outcomes / historical_spend_usd)
    )
    net_unit_margin = contribution_per_outcome_usd - incentive_cost_usd
    net_value = round(projected_outcomes * net_unit_margin - reservation_price_usd, 2)
    return {
        "projected_outcomes": projected_outcomes,
        "net_unit_margin_usd": round(net_unit_margin, 2),
        "projected_net_value_usd": net_value,
    }
