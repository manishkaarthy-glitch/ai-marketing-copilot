"""Generates realistic, brand-tailored starter ad, delivery, guardrail, and A/B test data."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from app.supabase_rest import SupabaseUserClient


def generate_starter_campaign_data(
    sb: SupabaseUserClient, campaign_id: str
) -> dict[str, Any]:
    """Populate a custom campaign with realistic multi-channel ads, deliveries, limits, and A/B data."""
    camps = sb.select("campaigns", {"id": f"eq.{campaign_id}"})
    if not camps:
        raise KeyError(f"Campaign '{campaign_id}' not found.")

    camp = camps[0]
    brand = camp["brand_name"].strip()
    title = camp["title"].strip()
    uid = sb.user.id

    today = date.today()
    d_deliv_1 = (today - timedelta(days=10)).isoformat()
    d_deliv_2 = (today - timedelta(days=9)).isoformat()
    d_deliv_recent = (today - timedelta(days=2)).isoformat()
    d_rep = (today - timedelta(days=4)).isoformat()
    d_today = today.isoformat()
    d_future_settle = (today + timedelta(days=4)).isoformat()

    def _tag(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [{**r, "campaign_id": campaign_id, "user_id": uid} for r in rows]

    scopes = [
        {
            "scope_code": "scope_ig_reels",
            "country": "US",
            "region": "National",
            "audience": f"{brand} High-Intent Shoppers 22-44",
            "platform": "Instagram",
            "channel": "instagram_reels",
            "eligible": 1,
            "max_spend_usd": 160.0,
        },
        {
            "scope_code": "scope_fb_feed",
            "country": "US",
            "region": "National",
            "audience": f"{brand} Retargeting & Deal Buyers 25-54",
            "platform": "Facebook",
            "channel": "facebook_feed",
            "eligible": 1,
            "max_spend_usd": 140.0,
        },
        {
            "scope_code": "scope_broad_display",
            "country": "US",
            "region": "National",
            "audience": "Cold Bargain Clickers 18-65",
            "platform": "Audience Network",
            "channel": "mobile_banner",
            "eligible": 1,
            "max_spend_usd": 120.0,
        },
    ]

    ads = [
        {
            "ad_code": "ad_video_showcase",
            "ad_source": "campaign",
            "brand": brand,
            "ad_copy": (
                f"{brand} — {title}: Watch close-up product highlights and customer favorites. "
                "Limited stock available with fast shipping."
            ),
            "cta": "Shop Now",
            "media_paths": [],
        },
        {
            "ad_code": "ad_bundle_carousel",
            "ad_source": "campaign",
            "brand": brand,
            "ad_copy": (
                f"{brand} — {title}: Multi-item value carousel with transparent pricing and "
                "easy size/style comparison."
            ),
            "cta": "Claim Offer",
            "media_paths": [],
        },
        {
            "ad_code": "ad_flash_clickbait",
            "ad_source": "campaign",
            "brand": brand,
            "ad_copy": (
                f"URGENT MYSTERY SALE! Up to 90% off {brand}?! Tap before midnight to see what is left!"
            ),
            "cta": "Learn More",
            "media_paths": [],
        },
    ]

    ad_limits = [
        {
            "limit_code": "lim_ig_video_cap",
            "scope_code": "scope_ig_reels",
            "ad_code": "ad_video_showcase",
            "max_spend_usd": 130.0,
            "remaining_capacity": 35,
            "effective_on": d_rep,
            "reported_on": d_rep,
            "reason": f"{brand} featured SKU inventory pacing cap on Instagram Reels ($130 max).",
        }
    ]

    deliveries = [
        {
            "delivery_code": "del_ig_video",
            "scope_code": "scope_ig_reels",
            "ad_code": "ad_video_showcase",
            "delivery_date": d_deliv_1,
            "impressions": 11200,
            "clicks": 385,
            "video_starts": 4900,
            "spend_usd": 96.0,
        },
        {
            "delivery_code": "del_ig_carousel",
            "scope_code": "scope_ig_reels",
            "ad_code": "ad_bundle_carousel",
            "delivery_date": d_deliv_1,
            "impressions": 10800,
            "clicks": 295,
            "video_starts": None,
            "spend_usd": 96.0,
        },
        {
            "delivery_code": "del_fb_carousel",
            "scope_code": "scope_fb_feed",
            "ad_code": "ad_bundle_carousel",
            "delivery_date": d_deliv_2,
            "impressions": 9400,
            "clicks": 270,
            "video_starts": None,
            "spend_usd": 90.0,
        },
        {
            "delivery_code": "del_display_clickbait",
            "scope_code": "scope_broad_display",
            "ad_code": "ad_flash_clickbait",
            "delivery_date": d_deliv_2,
            "impressions": 18500,
            "clicks": 520,
            "video_starts": None,
            "spend_usd": 80.0,
        },
        {
            "delivery_code": "del_fb_video_recent",
            "scope_code": "scope_fb_feed",
            "ad_code": "ad_video_showcase",
            "delivery_date": d_deliv_recent,
            "impressions": 5100,
            "clicks": 165,
            "video_starts": 2100,
            "spend_usd": 48.0,
        },
    ]

    outcomes = [
        {
            "report_code": "out_ig_video",
            "delivery_code": "del_ig_video",
            "event": "purchase",
            "stage": "outcome",
            "count": 16,
            "reported_on": d_rep,
            "settles_on": d_rep,
        },
        {
            "report_code": "fun_ig_video_cart",
            "delivery_code": "del_ig_video",
            "event": "add_to_cart",
            "stage": "funnel",
            "count": 48,
            "reported_on": d_rep,
            "settles_on": d_rep,
        },
        {
            "report_code": "out_ig_carousel",
            "delivery_code": "del_ig_carousel",
            "event": "purchase",
            "stage": "outcome",
            "count": 10,
            "reported_on": d_rep,
            "settles_on": d_rep,
        },
        {
            "report_code": "out_fb_carousel",
            "delivery_code": "del_fb_carousel",
            "event": "purchase",
            "stage": "outcome",
            "count": 12,
            "reported_on": d_rep,
            "settles_on": d_rep,
        },
        {
            "report_code": "out_display_clickbait",
            "delivery_code": "del_display_clickbait",
            "event": "purchase",
            "stage": "outcome",
            "count": 10,
            "reported_on": d_rep,
            "settles_on": d_rep,
        },
        {
            "report_code": "out_fb_video_pending",
            "delivery_code": "del_fb_video_recent",
            "event": "purchase",
            "stage": "outcome",
            "count": 9,
            "reported_on": d_today,
            "settles_on": d_future_settle,
        },
    ]

    secondary = [
        {
            "report_code": "sec_ig_video",
            "delivery_code": "del_ig_video",
            "metric": "refund_rate",
            "numerator": 1,
            "denominator": 32,
            "window_days": 7,
            "reported_on": d_rep,
            "settles_on": d_rep,
        },
        {
            "report_code": "sec_ig_carousel",
            "delivery_code": "del_ig_carousel",
            "metric": "refund_rate",
            "numerator": 1,
            "denominator": 25,
            "window_days": 7,
            "reported_on": d_rep,
            "settles_on": d_rep,
        },
        {
            "report_code": "sec_fb_carousel",
            "delivery_code": "del_fb_carousel",
            "metric": "refund_rate",
            "numerator": 1,
            "denominator": 25,
            "window_days": 7,
            "reported_on": d_rep,
            "settles_on": d_rep,
        },
        {
            "report_code": "sec_display_clickbait",
            "delivery_code": "del_display_clickbait",
            "metric": "refund_rate",
            "numerator": 9,
            "denominator": 50,
            "window_days": 7,
            "reported_on": d_rep,
            "settles_on": d_rep,
        },
        {
            "report_code": "sec_fb_video_pending",
            "delivery_code": "del_fb_video_recent",
            "metric": "refund_rate",
            "numerator": None,
            "denominator": 18,
            "window_days": 7,
            "reported_on": d_today,
            "settles_on": d_future_settle,
        },
    ]

    ab_tests = [
        {
            "comparison_code": "ab_ig_format_video_vs_carousel",
            "arm_code": "arm_video_showcase",
            "delivery_code": "del_ig_video",
            "assignment_method": "Randomized 50/50 user split on Instagram Reels",
            "changed_element": "Creative format (15s product motion video vs multi-card price carousel) and CTA (Shop Now vs Claim Offer)",
            "held_fixed": f"{brand} High-Intent Shoppers 22-44, Instagram Reels placement, $96 spend per arm",
            "reported_on": d_rep,
        },
        {
            "comparison_code": "ab_ig_format_video_vs_carousel",
            "arm_code": "arm_bundle_carousel",
            "delivery_code": "del_ig_carousel",
            "assignment_method": "Randomized 50/50 user split on Instagram Reels",
            "changed_element": "Creative format (15s product motion video vs multi-card price carousel) and CTA (Shop Now vs Claim Offer)",
            "held_fixed": f"{brand} High-Intent Shoppers 22-44, Instagram Reels placement, $96 spend per arm",
            "reported_on": d_rep,
        },
    ]

    video_segments = [
        {
            "segment_code": "seg_0_3s_hook",
            "delivery_code": "del_ig_video",
            "segment_start_ms": 0,
            "segment_end_ms": 3000,
            "playbacks_at_start": 4900,
            "playbacks_at_end": 3350,
            "cta_clicks": 45,
            "reported_on": d_rep,
        },
        {
            "segment_code": "seg_3_8s_offer",
            "delivery_code": "del_ig_video",
            "segment_start_ms": 3000,
            "segment_end_ms": 8000,
            "playbacks_at_start": 3350,
            "playbacks_at_end": 2720,
            "cta_clicks": 265,
            "reported_on": d_rep,
        },
    ]

    if not camp.get("brief_markdown"):
        sb.update(
            "campaigns",
            {"id": f"eq.{campaign_id}"},
            {
                "brief_markdown": (
                    f"# {brand} · {title}\n\n"
                    f"Drive profitable confirmed `purchase` conversions for **{brand}** ({title}) "
                    "across qualified social placements while keeping 7-day `refund_rate` <= 8.0%."
                )
            },
        )

    sb.insert("scopes", _tag(scopes), upsert=True, on_conflict="campaign_id,scope_code")
    sb.insert("ads", _tag(ads), upsert=True, on_conflict="campaign_id,ad_code")
    sb.insert("ad_limits", _tag(ad_limits), upsert=True, on_conflict="campaign_id,limit_code")
    sb.insert("deliveries", _tag(deliveries), upsert=True, on_conflict="campaign_id,delivery_code")
    sb.insert("outcome_reports", _tag(outcomes), upsert=True, on_conflict="campaign_id,report_code")
    sb.insert("secondary_reports", _tag(secondary), upsert=True, on_conflict="campaign_id,report_code")
    sb.insert(
        "ab_tests",
        _tag(ab_tests),
        upsert=True,
        on_conflict="campaign_id,comparison_code,arm_code,delivery_code",
    )
    sb.insert("video_segments", _tag(video_segments), upsert=True, on_conflict="campaign_id,segment_code")

    return {
        "campaign_id": campaign_id,
        "recommended_as_of": d_today,
        "recommended_deadline": (today + timedelta(days=8)).isoformat(),
        "recommended_budget_usd": 350.0,
        "recommended_success_event": "purchase",
        "recommended_secondary_metric": "refund_rate",
        "recommended_secondary_limit_pct": 8.0,
    }
