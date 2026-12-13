"""Deterministic Python budget optimization and financial constraint guardrail."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

from app.engine.campaign_analyzer import (
    CandidatePerformance,
    TestFeasibility,
    evaluate_candidate_performance,
    evaluate_test_feasibility,
)
from app.engine.models import CaseEvidence
from app.engine.schemas import (
    AllocationItem,
    CampaignPlanOutput,
    DecisionMetricItem,
    PrimaryMetricResult,
    ScopeRef,
    SecondaryMetricResult,
)

ExclusionReason = Literal[
    "ineligible_scope",
    "zero_spend_cap",
    "zero_remaining_capacity",
    "failing_secondary",
    "pending_secondary",
    "pending_outcome",
    "unavailable_metrics",
    "negative_or_zero_net_value",
    "below_min_confirmed_outcomes",
    "scope_cap_exhausted",
    "ad_cap_exhausted",
    "budget_exhausted",
    "single_ad_per_scope_limit",
]


class ExcludedCandidate(BaseModel):
    ad_id: str
    scope_id: str
    reason: ExclusionReason
    detail: str


class ScopeUtilization(BaseModel):
    scope_id: str
    eligible: bool
    scope_max_spend_usd: Optional[float] = None
    allocated_usd: float = 0.0
    remaining_scope_room_usd: Optional[float] = None


class BudgetOptimizationResult(BaseModel):
    case_id: str
    objective: str
    budget_usd: float
    allocations: list[AllocationItem] = Field(default_factory=list)
    unallocated_budget_usd: float
    decision_metrics: list[DecisionMetricItem] = Field(default_factory=list)
    excluded_candidates: list[ExcludedCandidate] = Field(default_factory=list)
    scope_utilization: list[ScopeUtilization] = Field(default_factory=list)
    test_feasibility: Optional[TestFeasibility] = None
    warnings: list[str] = Field(default_factory=list)


def _clean_currency(value: float) -> float:
    rounded = round(value, 2)
    return 0.0 if abs(rounded) < 1e-9 else rounded


def _candidate_rank_key(cand: CandidatePerformance, objective: str) -> tuple:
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
            cand.scope_id,
            cand.ad_id,
        )
    if objective == "max_confirmed_outcomes":
        return (
            -(cand.qualifying_outcomes or 0),
            cand.cost_per_outcome_usd if cand.cost_per_outcome_usd is not None else float("inf"),
            sec_tie if sec_tie is not None else float("inf"),
            cand.scope_id,
            cand.ad_id,
        )
    return (
        -(cand.net_contribution_per_dollar if cand.net_contribution_per_dollar is not None else float("-inf")),
        -(cand.net_value_usd if cand.net_value_usd is not None else float("-inf")),
        sec_tie if sec_tie is not None else float("inf"),
        cand.scope_id,
        cand.ad_id,
    )


def _to_decision_metric_item(cand: CandidatePerformance) -> DecisionMetricItem:
    return DecisionMetricItem(
        ad_variant_id=cand.ad_id,
        scope=ScopeRef(scope_id=cand.scope_id),
        spend_usd=cand.spend_usd,
        qualifying_outcomes=cand.qualifying_outcomes,
        primary=PrimaryMetricResult(
            name=cand.primary_metric_name,
            value=cand.primary_metric_value,
            unit=cand.primary_metric_unit,
            status=cand.primary_metric_status,
        ),
        secondary=SecondaryMetricResult(
            name=cand.secondary_metric_name,
            value=cand.secondary_rate_pct,
            unit="percent",
            status=cand.secondary_status,
            operator=cand.secondary_operator,  # type: ignore[arg-type]
            limit=cand.secondary_limit_pct,
            meets_limit=cand.meets_secondary_limit,
            numerator=cand.secondary_numerator,
            denominator=cand.secondary_denominator,
        ),
    )


def _ad_spend_cap_for_candidate(cand: CandidatePerformance) -> tuple[Optional[float], list[str]]:
    warnings: list[str] = []
    if cand.remaining_capacity is not None and cand.remaining_capacity <= 0:
        return 0.0, warnings
    if cand.ad_max_spend_usd is not None:
        return cand.ad_max_spend_usd, warnings
    if (
        cand.remaining_capacity is not None
        and cand.cost_per_outcome_usd is not None
        and cand.cost_per_outcome_usd > 0
    ):
        cap_from_capacity = _clean_currency(cand.remaining_capacity * cand.cost_per_outcome_usd)
        warnings.append(
            f"{cand.ad_id} in {cand.scope_id}: bounded by remaining_capacity={cand.remaining_capacity} * CPO=${cand.cost_per_outcome_usd}."
        )
        return cap_from_capacity, warnings
    return None, warnings


def optimize_budget(
    case_evidence: CaseEvidence,
    outcome_value_by_ad: Optional[dict[str, float]] = None,
    min_confirmed_outcomes: Optional[int] = None,
    allow_multiple_ads_per_scope: bool = True,
    require_positive_net_value: bool = True,
    proposed_test_per_arm_cost_usd: Optional[float] = None,
    proposed_test_one_time_fee_usd: float = 0.0,
    delivery_days: int = 0,
    reporting_window_days: int = 0,
    result_needed_by: Optional[str] = None,
) -> BudgetOptimizationResult:
    req = case_evidence.request
    budget = _clean_currency(max(0.0, req.budget_usd))
    per_ad_values = outcome_value_by_ad or {}

    evaluated = [
        evaluate_candidate_performance(s, req, outcome_value_usd=per_ad_values.get(s.ad_id))
        for s in case_evidence.candidate_summaries
    ]
    decision_metrics = [_to_decision_metric_item(c) for c in evaluated]

    excluded: list[ExcludedCandidate] = []
    warnings: list[str] = []
    eligible_winners: list[CandidatePerformance] = []

    for c in evaluated:
        if c.readiness == "ineligible_scope":
            excluded.append(ExcludedCandidate(ad_id=c.ad_id, scope_id=c.scope_id, reason="ineligible_scope", detail="Scope marked eligible=0."))
            continue
        if c.remaining_capacity is not None and c.remaining_capacity <= 0:
            excluded.append(ExcludedCandidate(ad_id=c.ad_id, scope_id=c.scope_id, reason="zero_remaining_capacity", detail="remaining_capacity=0."))
            continue
        if c.readiness == "zero_spend_cap":
            excluded.append(ExcludedCandidate(ad_id=c.ad_id, scope_id=c.scope_id, reason="zero_spend_cap", detail="Effective spend cap is $0."))
            continue
        if c.readiness in ("failing_secondary", "pending_secondary", "pending_outcome", "unavailable_metrics"):
            excluded.append(ExcludedCandidate(ad_id=c.ad_id, scope_id=c.scope_id, reason=c.readiness, detail=f"Primary={c.primary_metric_status}, Secondary={c.secondary_status}."))
            continue
        if min_confirmed_outcomes is not None and (c.qualifying_outcomes is None or c.qualifying_outcomes < min_confirmed_outcomes):
            excluded.append(ExcludedCandidate(ad_id=c.ad_id, scope_id=c.scope_id, reason="below_min_confirmed_outcomes", detail=f"Outcomes={c.qualifying_outcomes} < {min_confirmed_outcomes}."))
            continue
        if req.objective == "net_value" and require_positive_net_value and (c.net_value_usd is None or c.net_value_usd <= 0):
            excluded.append(ExcludedCandidate(ad_id=c.ad_id, scope_id=c.scope_id, reason="negative_or_zero_net_value", detail=f"Net value={c.net_value_usd} <= 0."))
            continue
        eligible_winners.append(c)

    eligible_winners.sort(key=lambda c: _candidate_rank_key(c, req.objective))

    remaining_budget = budget
    scope_used: dict[str, float] = {}
    scope_caps = {s.scope_id: s.max_spend_usd for s in case_evidence.scopes}
    funded_scopes: set[str] = set()
    allocations: list[AllocationItem] = []

    for cand in eligible_winners:
        if remaining_budget <= 0:
            excluded.append(ExcludedCandidate(ad_id=cand.ad_id, scope_id=cand.scope_id, reason="budget_exhausted", detail="Budget reached $0."))
            continue
        if not allow_multiple_ads_per_scope and cand.scope_id in funded_scopes:
            excluded.append(ExcludedCandidate(ad_id=cand.ad_id, scope_id=cand.scope_id, reason="single_ad_per_scope_limit", detail="Scope already funded."))
            continue

        scope_cap = scope_caps.get(cand.scope_id)
        already_in_scope = scope_used.get(cand.scope_id, 0.0)
        scope_room = _clean_currency(max(0.0, scope_cap - already_in_scope)) if scope_cap is not None else remaining_budget
        if scope_cap is not None and scope_room <= 0:
            excluded.append(ExcludedCandidate(ad_id=cand.ad_id, scope_id=cand.scope_id, reason="scope_cap_exhausted", detail="Scope cap reached."))
            continue

        ad_cap, cap_warnings = _ad_spend_cap_for_candidate(cand)
        warnings.extend(cap_warnings)
        ad_room = ad_cap if ad_cap is not None else remaining_budget
        if ad_room <= 0:
            excluded.append(ExcludedCandidate(ad_id=cand.ad_id, scope_id=cand.scope_id, reason="ad_cap_exhausted", detail="Ad cap reached."))
            continue

        alloc_amt = _clean_currency(min(remaining_budget, scope_room, ad_room))
        if alloc_amt <= 0:
            continue

        allocations.append(AllocationItem(ad_variant_id=cand.ad_id, scope=ScopeRef(scope_id=cand.scope_id), allocation_usd=alloc_amt))
        scope_used[cand.scope_id] = _clean_currency(already_in_scope + alloc_amt)
        funded_scopes.add(cand.scope_id)
        remaining_budget = _clean_currency(remaining_budget - alloc_amt)

    unallocated = _clean_currency(budget - sum(a.allocation_usd for a in allocations))
    utilization = [
        ScopeUtilization(
            scope_id=s.scope_id,
            eligible=(s.eligible == 1),
            scope_max_spend_usd=s.max_spend_usd,
            allocated_usd=scope_used.get(s.scope_id, 0.0),
            remaining_scope_room_usd=(
                _clean_currency(max(0.0, s.max_spend_usd - scope_used.get(s.scope_id, 0.0)))
                if s.max_spend_usd is not None
                else None
            ),
        )
        for s in case_evidence.scopes
    ]

    test_feasibility = (
        evaluate_test_feasibility(
            available_budget_usd=unallocated,
            per_arm_cost_usd=proposed_test_per_arm_cost_usd,
            one_time_fee_usd=proposed_test_one_time_fee_usd,
            delivery_days=delivery_days,
            reporting_window_days=reporting_window_days,
            as_of=req.as_of,
            result_needed_by=result_needed_by,
        )
        if (proposed_test_per_arm_cost_usd is not None or result_needed_by is not None)
        else None
    )

    return BudgetOptimizationResult(
        case_id=req.case_id,
        objective=req.objective,
        budget_usd=budget,
        allocations=allocations,
        unallocated_budget_usd=unallocated,
        decision_metrics=decision_metrics,
        excluded_candidates=excluded,
        scope_utilization=utilization,
        test_feasibility=test_feasibility,
        warnings=warnings,
    )


def validate_plan_financials(
    plan: CampaignPlanOutput,
    case_evidence: CaseEvidence,
    outcome_value_by_ad: Optional[dict[str, float]] = None,
    min_confirmed_outcomes: Optional[int] = None,
) -> list[str]:
    violations: list[str] = []
    req = case_evidence.request
    total_allocated = _clean_currency(sum(a.allocation_usd for a in plan.allocations_json))
    if total_allocated > req.budget_usd + 1e-2:
        violations.append(f"Total allocated ${total_allocated} exceeds budget ${req.budget_usd}.")
    if abs((total_allocated + plan.unallocated_budget_usd) - req.budget_usd) > 1e-2:
        violations.append(f"Budget mismatch: ${total_allocated} + ${plan.unallocated_budget_usd} != ${req.budget_usd}.")

    per_ad_values = outcome_value_by_ad or {}
    eval_by_pair = {
        (s.ad_id, s.scope_id): evaluate_candidate_performance(s, req, outcome_value_usd=per_ad_values.get(s.ad_id))
        for s in case_evidence.candidate_summaries
    }
    scope_by_id = {s.scope_id: s for s in case_evidence.scopes}
    scope_spend_totals: dict[str, float] = {}
    pair_spend_totals: dict[tuple[str, str], float] = {}

    for alloc in plan.allocations_json:
        aid, sid = alloc.ad_variant_id, alloc.scope.scope_id
        if alloc.allocation_usd <= 0:
            violations.append(f"Candidate ({aid}, {sid}) has non-positive allocation_usd=${alloc.allocation_usd}.")
            continue
        scope_spend_totals[sid] = _clean_currency(scope_spend_totals.get(sid, 0.0) + alloc.allocation_usd)
        pair_spend_totals[(aid, sid)] = _clean_currency(pair_spend_totals.get((aid, sid), 0.0) + alloc.allocation_usd)

        sc = scope_by_id.get(sid)
        if sc is None:
            violations.append(f"Scope '{sid}' does not belong to this campaign.")
            continue
        if sc.eligible != 1:
            violations.append(f"Scope '{sid}' is ineligible (eligible={sc.eligible}).")

        cand = eval_by_pair.get((aid, sid))
        if cand is None:
            violations.append(f"Candidate ({aid}, {sid}) has no historical evidence by as_of={req.as_of}.")
            continue
        if cand.secondary_status != "confirmed" or cand.meets_secondary_limit is not True:
            violations.append(f"Candidate ({aid}, {sid}) failed or pending secondary limit.")
        primary_ok = cand.primary_metric_status == "confirmed" or (
            req.objective == "net_value"
            and req.outcome_value_usd is None
            and outcome_value_by_ad is None
            and cand.qualifying_outcome_status == "confirmed"
        )
        if not primary_ok:
            violations.append(f"Candidate ({aid}, {sid}) primary metric is not confirmed.")
        if cand.remaining_capacity is not None and cand.remaining_capacity <= 0:
            violations.append(f"Candidate ({aid}, {sid}) has remaining_capacity=0.")
        if cand.ad_max_spend_usd is not None and pair_spend_totals[(aid, sid)] > cand.ad_max_spend_usd + 1e-2:
            violations.append(f"Candidate ({aid}, {sid}) exceeds ad_max_spend_usd ${cand.ad_max_spend_usd}.")
        if min_confirmed_outcomes is not None and (cand.qualifying_outcomes is None or cand.qualifying_outcomes < min_confirmed_outcomes):
            violations.append(f"Candidate ({aid}, {sid}) below required min_confirmed_outcomes={min_confirmed_outcomes}.")

    for sid, spent in scope_spend_totals.items():
        sc = scope_by_id.get(sid)
        if sc is not None and sc.max_spend_usd is not None and spent > sc.max_spend_usd + 1e-2:
            violations.append(f"Scope '{sid}' total ${spent} exceeds scope max_spend_usd ${sc.max_spend_usd}.")

    return violations


def enforce_financial_constraints(
    plan: CampaignPlanOutput,
    case_evidence: CaseEvidence,
    outcome_value_by_ad: Optional[dict[str, float]] = None,
    min_confirmed_outcomes: Optional[int] = None,
) -> tuple[CampaignPlanOutput, list[str]]:
    violations = validate_plan_financials(
        plan,
        case_evidence,
        outcome_value_by_ad=outcome_value_by_ad,
        min_confirmed_outcomes=min_confirmed_outcomes,
    )
    if not violations:
        return plan, []
    opt = optimize_budget(
        case_evidence,
        outcome_value_by_ad=outcome_value_by_ad,
        min_confirmed_outcomes=min_confirmed_outcomes,
    )
    corrected = plan.model_copy(
        update={
            "allocations_json": opt.allocations,
            "unallocated_budget_usd": opt.unallocated_budget_usd,
        }
    )
    return corrected, violations
