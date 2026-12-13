"""Assembles <= as_of filtered CaseEvidence from Supabase campaign rows."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from app.engine.models import (
    ABTestArm,
    ABTestRecord,
    AdLimitRecord,
    AdRecord,
    CampaignBrief,
    CaseEvidence,
    CaseScopeRecord,
    DeliveryEvidence,
    MarketingRequest,
    MediaAsset,
    OutcomeSnapshot,
    ReportStatus,
    SecondarySnapshot,
    VideoSegmentRecord,
    build_candidate_summaries,
)
from app.supabase_rest import SupabaseUserClient

_IMG_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
_VID_EXTS = {".mp4", ".mov", ".webm", ".mkv"}


def _select_latest(
    rows: list[dict[str, Any]], key_fields: tuple[str, ...], order_fields: tuple[str, ...]
) -> list[dict[str, Any]]:
    best: dict[tuple[Any, ...], dict[str, Any]] = {}
    for row in rows:
        key = tuple(row.get(k) for k in key_fields)
        if key not in best:
            best[key] = row
            continue
        cur_ord = tuple(str(row.get(f) or "") for f in order_fields)
        prev_ord = tuple(str(best[key].get(f) or "") for f in order_fields)
        if cur_ord > prev_ord:
            best[key] = row
    return list(best.values())


def _parse_media_paths(paths: list[str] | None) -> list[MediaAsset]:
    assets: list[MediaAsset] = []
    for raw in paths or []:
        p = raw.strip()
        if not p:
            continue
        ext = Path(p).suffix.lower()
        m_type = "image" if ext in _IMG_EXTS else ("video" if ext in _VID_EXTS else "other")
        assets.append(
            MediaAsset(
                relative_path=Path(p).name,
                storage_path=p,
                media_type=m_type,  # type: ignore[arg-type]
                exists=True,
            )
        )
    return assets


def _outcome_status(count: Optional[int], settles_on: Optional[str], as_of: str) -> ReportStatus:
    if count is None or (settles_on is not None and settles_on > as_of):
        return "pending"
    return "confirmed"


def _secondary_status(
    numerator: Optional[int], denominator: Optional[int], settles_on: Optional[str], as_of: str
) -> ReportStatus:
    if numerator is None or (settles_on is not None and settles_on > as_of):
        return "pending"
    if denominator is None or denominator <= 0:
        return "unavailable"
    return "confirmed"


def assemble_case_evidence(
    campaign_row: dict[str, Any],
    scope_rows: list[dict[str, Any]],
    ad_rows: list[dict[str, Any]],
    limit_rows: list[dict[str, Any]],
    delivery_rows: list[dict[str, Any]],
    outcome_rows: list[dict[str, Any]],
    secondary_rows: list[dict[str, Any]],
    ab_rows: list[dict[str, Any]],
    video_rows: list[dict[str, Any]],
    request: MarketingRequest,
) -> CaseEvidence:
    """Pure deterministic builder turning raw DB rows into <= as_of filtered CaseEvidence."""
    as_of = request.as_of
    brief = CampaignBrief(
        campaign_id=str(campaign_row["id"]),
        brief_path="supabase",
        content=campaign_row.get("brief_markdown") or f"# {campaign_row['brand_name']} · {campaign_row['title']}",
    )

    client_scopes: list[CaseScopeRecord] = []
    peer_scopes: list[CaseScopeRecord] = []
    for r in sorted(scope_rows, key=lambda x: x["scope_code"]):
        rec = CaseScopeRecord(
            scope_id=r["scope_code"],
            case_id=None if r.get("is_peer") else request.case_id,
            country=r["country"],
            region=r.get("region"),
            audience=r["audience"],
            platform=r["platform"],
            channel=r["channel"],
            device=r.get("device"),
            os=r.get("os"),
            language=r.get("language"),
            age_band=r.get("age_band"),
            eligible=None if r.get("is_peer") else r.get("eligible"),
            max_spend_usd=None if r.get("is_peer") else r.get("max_spend_usd"),
        )
        if r.get("is_peer"):
            peer_scopes.append(rec)
        else:
            client_scopes.append(rec)

    ads = [
        AdRecord(
            ad_id=r["ad_code"],
            campaign_id=str(campaign_row["id"]),
            ad_copy=r.get("ad_copy"),
            cta=r.get("cta"),
            media_path="\n".join(r.get("media_paths") or []),
            media_files=_parse_media_paths(r.get("media_paths")),
            ad_source=r.get("ad_source", "campaign"),
            brand=r["brand"],
        )
        for r in sorted(ad_rows, key=lambda x: x["ad_code"])
    ]

    # Filter deliveries <= as_of
    valid_deliveries = [d for d in delivery_rows if d["delivery_date"] <= as_of]
    valid_del_codes = {d["delivery_code"] for d in valid_deliveries}

    # Outcome & funnel snapshots <= as_of (dedup by delivery_code, stage, event)
    out_filtered = [
        o for o in outcome_rows if o["delivery_code"] in valid_del_codes and o["reported_on"] <= as_of
    ]
    out_latest = _select_latest(
        out_filtered, ("delivery_code", "stage", "event"), ("reported_on", "report_code")
    )
    outcomes_by_del: dict[str, list[OutcomeSnapshot]] = {}
    funnels_by_del: dict[str, list[OutcomeSnapshot]] = {}
    for o in out_latest:
        st = _outcome_status(o.get("count"), o.get("settles_on"), as_of)
        snap = OutcomeSnapshot(
            report_id=o["report_code"],
            delivery_id=o["delivery_code"],
            event=o["event"],
            stage=o["stage"],
            count=o.get("count") if st == "confirmed" else None,
            reported_on=o["reported_on"],
            settles_on=o.get("settles_on"),
            measurement_definition=o.get("measurement_definition"),
            status=st,
            matches_success_event=(o["stage"] == "outcome" and o["event"] == request.success_event),
        )
        target = outcomes_by_del if o["stage"] == "outcome" else funnels_by_del
        target.setdefault(o["delivery_code"], []).append(snap)

    # Secondary snapshots <= as_of (dedup by delivery_code, metric)
    sec_filtered = [
        s for s in secondary_rows if s["delivery_code"] in valid_del_codes and s["reported_on"] <= as_of
    ]
    sec_latest = _select_latest(
        sec_filtered, ("delivery_code", "metric"), ("reported_on", "report_code")
    )
    sec_by_del: dict[str, list[SecondarySnapshot]] = {}
    for s in sec_latest:
        st = _secondary_status(s.get("numerator"), s.get("denominator"), s.get("settles_on"), as_of)
        rate = (
            round(100.0 * s["numerator"] / s["denominator"], 2)
            if st == "confirmed" and s.get("numerator") is not None and s.get("denominator")
            else None
        )
        snap_s = SecondarySnapshot(
            report_id=s["report_code"],
            delivery_id=s["delivery_code"],
            metric=s["metric"],
            numerator=s.get("numerator") if st == "confirmed" else None,
            denominator=s.get("denominator"),
            window_days=s.get("window_days", 7),
            reported_on=s["reported_on"],
            settles_on=s.get("settles_on"),
            status=st,
            rate_pct=rate,
            matches_secondary_metric=(s["metric"] == request.secondary_metric),
        )
        sec_by_del.setdefault(s["delivery_code"], []).append(snap_s)

    # Video segments <= as_of
    vid_filtered = [
        v for v in video_rows if v["delivery_code"] in valid_del_codes and v["reported_on"] <= as_of
    ]
    vid_latest = _select_latest(
        vid_filtered,
        ("delivery_code", "segment_start_ms", "segment_end_ms"),
        ("reported_on", "segment_code"),
    )
    vid_by_del: dict[str, list[VideoSegmentRecord]] = {}
    for v in vid_latest:
        vid_by_del.setdefault(v["delivery_code"], []).append(
            VideoSegmentRecord(
                segment_report_id=v["segment_code"],
                delivery_id=v["delivery_code"],
                segment_start_ms=v["segment_start_ms"],
                segment_end_ms=v["segment_end_ms"],
                playbacks_at_start=v["playbacks_at_start"],
                playbacks_at_end=v["playbacks_at_end"],
                cta_clicks=v.get("cta_clicks"),
                reported_on=v["reported_on"],
            )
        )

    client_scope_ids = {s.scope_id for s in client_scopes}
    peer_scope_ids = {s.scope_id for s in peer_scopes}

    client_deliveries: list[DeliveryEvidence] = []
    peer_deliveries: list[DeliveryEvidence] = []
    for d in sorted(valid_deliveries, key=lambda x: (x["delivery_date"], x["delivery_code"])):
        dc = d["delivery_code"]
        dev = DeliveryEvidence(
            delivery_id=dc,
            scope_id=d["scope_code"],
            ad_id=d["ad_code"],
            delivery_date=d["delivery_date"],
            impressions=d["impressions"],
            clicks=d["clicks"],
            interactions=d.get("interactions"),
            video_starts=d.get("video_starts"),
            spend_usd=d["spend_usd"],
            outcome_reports=outcomes_by_del.get(dc, []),
            funnel_reports=funnels_by_del.get(dc, []),
            secondary_reports=sec_by_del.get(dc, []),
            video_segments=sorted(
                vid_by_del.get(dc, []), key=lambda s: (s.segment_start_ms, s.segment_end_ms)
            ),
        )
        if d["scope_code"] in client_scope_ids:
            client_deliveries.append(dev)
        elif d["scope_code"] in peer_scope_ids:
            peer_deliveries.append(dev)

    # Ad limits <= as_of
    vis_limits = [
        l for l in limit_rows if l["scope_code"] in client_scope_ids and l["reported_on"] <= as_of
    ]
    eff_rows = [l for l in vis_limits if l["effective_on"] <= as_of]
    up_rows = [l for l in vis_limits if l["effective_on"] > as_of]
    latest_eff = _select_latest(
        eff_rows, ("scope_code", "ad_code"), ("effective_on", "reported_on", "limit_code")
    )
    active_limits = [
        AdLimitRecord(
            limit_id=l["limit_code"],
            scope_id=l["scope_code"],
            ad_id=l["ad_code"],
            max_spend_usd=l.get("max_spend_usd"),
            remaining_capacity=l.get("remaining_capacity"),
            effective_on=l["effective_on"],
            reported_on=l["reported_on"],
            reason=l.get("reason", ""),
            is_effective_at_cutoff=True,
        )
        for l in latest_eff
    ]
    upcoming_limits = [
        AdLimitRecord(
            limit_id=l["limit_code"],
            scope_id=l["scope_code"],
            ad_id=l["ad_code"],
            max_spend_usd=l.get("max_spend_usd"),
            remaining_capacity=l.get("remaining_capacity"),
            effective_on=l["effective_on"],
            reported_on=l["reported_on"],
            reason=l.get("reason", ""),
            is_effective_at_cutoff=False,
        )
        for l in up_rows
    ]

    # A/B tests <= as_of
    client_del_ids = {d.delivery_id for d in client_deliveries}
    grouped_ab: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for r in ab_rows:
        if r["delivery_code"] in client_del_ids and r["reported_on"] <= as_of:
            grouped_ab.setdefault(r["comparison_code"], {}).setdefault(r["arm_code"], []).append(r)

    ab_tests: list[ABTestRecord] = []
    for cid in sorted(grouped_ab):
        arms = [
            ABTestArm(
                arm_id=aid,
                delivery_ids=[x["delivery_code"] for x in grouped_ab[cid][aid]],
                assignment_methods=list(dict.fromkeys(x["assignment_method"] for x in grouped_ab[cid][aid])),
                changed_elements=list(dict.fromkeys(x["changed_element"] for x in grouped_ab[cid][aid])),
                held_fixed_notes=list(dict.fromkeys(x["held_fixed"] for x in grouped_ab[cid][aid])),
                reported_on_dates=sorted({x["reported_on"] for x in grouped_ab[cid][aid]}),
            )
            for aid in sorted(grouped_ab[cid])
        ]
        ab_tests.append(ABTestRecord(comparison_id=cid, arms=arms))

    summaries = build_candidate_summaries(request, client_scopes, client_deliveries, active_limits)

    return CaseEvidence(
        request=request,
        brief=brief,
        scopes=client_scopes,
        ads=ads,
        active_ad_limits=active_limits,
        upcoming_ad_limits=upcoming_limits,
        deliveries=client_deliveries,
        peer_scopes=peer_scopes,
        peer_deliveries=peer_deliveries,
        ab_tests=ab_tests,
        candidate_summaries=summaries,
    )


def load_evidence_from_supabase(
    sb: SupabaseUserClient, campaign_id: str, request: MarketingRequest
) -> CaseEvidence:
    """Fetch a user's campaign & child tables from Cloud Supabase and assemble CaseEvidence."""
    camps = sb.select("campaigns", {"id": f"eq.{campaign_id}"})
    if not camps:
        raise KeyError(f"Campaign '{campaign_id}' not found.")
    f_camp = {"campaign_id": f"eq.{campaign_id}"}
    return assemble_case_evidence(
        campaign_row=camps[0],
        scope_rows=sb.select("scopes", f_camp),
        ad_rows=sb.select("ads", f_camp),
        limit_rows=sb.select("ad_limits", f_camp),
        delivery_rows=sb.select("deliveries", f_camp),
        outcome_rows=sb.select("outcome_reports", f_camp),
        secondary_rows=sb.select("secondary_reports", f_camp),
        ab_rows=sb.select("ab_tests", f_camp),
        video_rows=sb.select("video_segments", f_camp),
        request=request,
    )
