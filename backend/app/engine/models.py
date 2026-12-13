"""Core evidence and candidate models shared across Supabase loader and AI engine."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

ReportStatus = Literal["confirmed", "pending", "unavailable"]


class MarketingRequest(BaseModel):
    """Decision request submitted by a SaaS user."""

    case_id: str
    campaign_id: str
    question: str
    as_of: str
    decision_deadline: str
    budget_usd: float
    objective: Literal["cost_per_outcome", "max_confirmed_outcomes", "net_value"]
    success_event: str
    outcome_value_usd: Optional[float] = None
    incentive_cost_usd: Optional[float] = None
    secondary_metric: str
    secondary_operator: Literal["<=", ">=", "<", ">"] = "<="
    secondary_limit_pct: float


class MediaAsset(BaseModel):
    """Single creative media asset (Supabase Storage path or bundled demo file)."""

    relative_path: str
    storage_path: str = ""
    media_type: Literal["image", "video", "other"]
    exists: bool = True


class AdRecord(BaseModel):
    """Campaign or peer ad creative."""

    ad_id: str
    campaign_id: str
    ad_copy: Optional[str] = None
    cta: Optional[str] = None
    media_path: str = ""
    media_files: list[MediaAsset] = Field(default_factory=list)
    ad_source: Literal["campaign", "peer"] = "campaign"
    brand: str


class CaseScopeRecord(BaseModel):
    """Market, audience, and placement scope with eligibility and spend cap."""

    scope_id: str
    case_id: Optional[str] = None
    country: str
    region: Optional[str] = None
    audience: str
    platform: str
    channel: str
    device: Optional[str] = None
    os: Optional[str] = None
    language: Optional[str] = None
    age_band: Optional[str] = None
    eligible: Optional[int] = None
    max_spend_usd: Optional[float] = None


class AdLimitRecord(BaseModel):
    """Ad-specific spending or unit fulfillment cap."""

    limit_id: str
    scope_id: str
    ad_id: str
    max_spend_usd: Optional[float] = None
    remaining_capacity: Optional[int] = None
    effective_on: str
    reported_on: str
    reason: str = ""
    is_effective_at_cutoff: bool = True


class OutcomeSnapshot(BaseModel):
    """Latest snapshot <= as_of for an outcome or funnel event."""

    report_id: str
    delivery_id: str
    event: str
    stage: Literal["funnel", "outcome"]
    count: Optional[int] = None
    reported_on: str
    settles_on: Optional[str] = None
    measurement_definition: Optional[str] = None
    status: ReportStatus
    matches_success_event: bool = False


class SecondarySnapshot(BaseModel):
    """Latest snapshot <= as_of for a secondary guardrail metric."""

    report_id: str
    delivery_id: str
    metric: str
    numerator: Optional[int] = None
    denominator: Optional[int] = None
    window_days: int
    reported_on: str
    settles_on: Optional[str] = None
    status: ReportStatus
    rate_pct: Optional[float] = None
    matches_secondary_metric: bool = False


class VideoSegmentRecord(BaseModel):
    """Timestamp playback retention and CTA engagement segment."""

    segment_report_id: str
    delivery_id: str
    segment_start_ms: int
    segment_end_ms: int
    playbacks_at_start: int
    playbacks_at_end: int
    cta_clicks: Optional[int] = None
    reported_on: str


class DeliveryEvidence(BaseModel):
    """Single historical delivery record enriched with <= as_of snapshots."""

    delivery_id: str
    scope_id: str
    ad_id: str
    delivery_date: str
    impressions: int
    clicks: int
    interactions: Optional[int] = None
    video_starts: Optional[int] = None
    spend_usd: float
    outcome_reports: list[OutcomeSnapshot] = Field(default_factory=list)
    funnel_reports: list[OutcomeSnapshot] = Field(default_factory=list)
    secondary_reports: list[SecondarySnapshot] = Field(default_factory=list)
    video_segments: list[VideoSegmentRecord] = Field(default_factory=list)


class ABTestArm(BaseModel):
    """Single arm of an A/B comparison."""

    arm_id: str
    delivery_ids: list[str]
    assignment_methods: list[str]
    changed_elements: list[str]
    held_fixed_notes: list[str]
    reported_on_dates: list[str]


class ABTestRecord(BaseModel):
    """Completed A/B comparison visible by as_of."""

    comparison_id: str
    arms: list[ABTestArm]


class CandidateSummary(BaseModel):
    """Deterministic roll-up per (ad_id, scope_id) using only <= as_of evidence."""

    ad_id: str
    scope_id: str
    eligible: bool
    delivery_ids: list[str] = Field(default_factory=list)
    total_spend_usd: float = 0.0
    qualifying_outcomes: Optional[int] = None
    qualifying_outcome_status: ReportStatus = "unavailable"
    cost_per_outcome_usd: Optional[float] = None
    cost_per_outcome_status: ReportStatus = "unavailable"
    secondary_numerator: Optional[int] = None
    secondary_denominator: Optional[int] = None
    secondary_rate_pct: Optional[float] = None
    secondary_status: ReportStatus = "unavailable"
    meets_secondary_limit: Optional[bool] = None
    scope_max_spend_usd: Optional[float] = None
    ad_max_spend_usd: Optional[float] = None
    effective_max_spend_usd: Optional[float] = None
    remaining_capacity: Optional[int] = None
    active_limit_id: Optional[str] = None


class CampaignBrief(BaseModel):
    """Campaign brief document."""

    campaign_id: str
    brief_path: str = "supabase"
    content: str


class CaseEvidence(BaseModel):
    """Complete <= as_of evidence bundle for one decision run."""

    request: MarketingRequest
    brief: Optional[CampaignBrief] = None
    scopes: list[CaseScopeRecord] = Field(default_factory=list)
    ads: list[AdRecord] = Field(default_factory=list)
    active_ad_limits: list[AdLimitRecord] = Field(default_factory=list)
    upcoming_ad_limits: list[AdLimitRecord] = Field(default_factory=list)
    deliveries: list[DeliveryEvidence] = Field(default_factory=list)
    peer_scopes: list[CaseScopeRecord] = Field(default_factory=list)
    peer_deliveries: list[DeliveryEvidence] = Field(default_factory=list)
    ab_tests: list[ABTestRecord] = Field(default_factory=list)
    candidate_summaries: list[CandidateSummary] = Field(default_factory=list)


def evaluate_secondary_limit(
    rate_pct: Optional[float], operator: str, limit_pct: float
) -> Optional[bool]:
    if rate_pct is None:
        return None
    if operator == "<=":
        return rate_pct <= limit_pct
    if operator == ">=":
        return rate_pct >= limit_pct
    if operator == "<":
        return rate_pct < limit_pct
    if operator == ">":
        return rate_pct > limit_pct
    raise ValueError(f"Unsupported secondary_operator: {operator}")


def build_candidate_summaries(
    request: MarketingRequest,
    scopes: list[CaseScopeRecord],
    deliveries: list[DeliveryEvidence],
    active_limits: list[AdLimitRecord],
) -> list[CandidateSummary]:
    """Deterministically roll up deliveries and caps per (ad_id, scope_id)."""
    scope_by_id = {s.scope_id: s for s in scopes}
    limit_by_pair = {(lim.scope_id, lim.ad_id): lim for lim in active_limits}
    deliveries_by_pair: dict[tuple[str, str], list[DeliveryEvidence]] = {}
    for d in deliveries:
        deliveries_by_pair.setdefault((d.scope_id, d.ad_id), []).append(d)

    all_pairs = sorted(set(deliveries_by_pair.keys()) | set(limit_by_pair.keys()))
    summaries: list[CandidateSummary] = []

    for scope_id, ad_id in all_pairs:
        scope = scope_by_id.get(scope_id)
        if scope is None:
            continue
        pair_deliveries = deliveries_by_pair.get((scope_id, ad_id), [])
        lim = limit_by_pair.get((scope_id, ad_id))
        total_spend = round(sum(d.spend_usd for d in pair_deliveries), 2)

        matching_outcomes = [
            o
            for d in pair_deliveries
            for o in d.outcome_reports
            if o.matches_success_event
        ]
        if not matching_outcomes:
            out_count, out_status = None, "unavailable"
        elif any(o.status == "pending" for o in matching_outcomes):
            out_count, out_status = None, "pending"
        else:
            out_count = sum(o.count or 0 for o in matching_outcomes)
            out_status = "confirmed"

        if out_status == "confirmed" and out_count is not None and out_count > 0:
            cpo = round(total_spend / out_count, 2)
            cpo_status: ReportStatus = "confirmed"
        elif out_status == "pending":
            cpo, cpo_status = None, "pending"
        else:
            cpo, cpo_status = None, "unavailable"

        matching_sec = [
            s
            for d in pair_deliveries
            for s in d.secondary_reports
            if s.matches_secondary_metric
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

        meets_limit = evaluate_secondary_limit(
            sec_rate, request.secondary_operator, request.secondary_limit_pct
        )
        caps = [
            c
            for c in (scope.max_spend_usd, lim.max_spend_usd if lim else None)
            if c is not None
        ]
        effective_cap = min(caps) if caps else None

        summaries.append(
            CandidateSummary(
                ad_id=ad_id,
                scope_id=scope_id,
                eligible=(scope.eligible == 1),
                delivery_ids=[d.delivery_id for d in pair_deliveries],
                total_spend_usd=total_spend,
                qualifying_outcomes=out_count,
                qualifying_outcome_status=out_status,
                cost_per_outcome_usd=cpo,
                cost_per_outcome_status=cpo_status,
                secondary_numerator=sec_num,
                secondary_denominator=sec_den,
                secondary_rate_pct=sec_rate,
                secondary_status=sec_status,
                meets_secondary_limit=meets_limit,
                scope_max_spend_usd=scope.max_spend_usd,
                ad_max_spend_usd=lim.max_spend_usd if lim else None,
                effective_max_spend_usd=effective_cap,
                remaining_capacity=lim.remaining_capacity if lim else None,
                active_limit_id=lim.limit_id if lim else None,
            )
        )

    return summaries
