"""1-Click Demo Campaign Seeder for AI Marketing Copilot."""

from __future__ import annotations

from typing import Any

from app.supabase_rest import SupabaseUserClient

DEMO_CAMPAIGNS: list[dict[str, Any]] = [
    {
        "brand_name": "Starbucks",
        "title": "App First-Order & Scheduled Pickup Video Opener",
        "brief_markdown": (
            "# Starbucks · App First-Order Campaign\n\n"
            "Drive new customers in Boston and Seattle to install the Starbucks app and place "
            "their first fulfilled paid pickup order while keeping 7-day app uninstalls <= 10%."
        ),
        "default_preset": {
            "as_of": "2026-06-05",
            "decision_deadline": "2026-06-07",
            "budget_usd": 180.0,
            "objective": "cost_per_outcome",
            "success_event": "first_fulfilled_attributed_app_order",
            "secondary_metric": "seven_day_uninstall_rate",
            "secondary_operator": "<=",
            "secondary_limit_pct": 10.0,
            "question": (
                "Boston's cheaper Starbucks video is on the booking list and Seattle has a video and "
                "a text ad under review. Divide the $180 using the completed Boston comparison and the "
                "Seattle reports visible at cutoff. Explain why the pending Seattle text result cannot "
                "change today's booking, then propose an opening-shot test with a timestamp."
            ),
        },
        "scopes": [
            {
                "scope_code": "scope_boston",
                "country": "US",
                "region": "Boston",
                "audience": "Commuters new to Starbucks mobile order",
                "platform": "Instagram",
                "channel": "instagram_reels",
                "device": "mobile",
                "os": "iOS",
                "language": "en-US",
                "age_band": "25-44",
                "eligible": 1,
                "max_spend_usd": 70.0,
            },
            {
                "scope_code": "scope_seattle",
                "country": "US",
                "region": "Seattle",
                "audience": "Commuters new to Starbucks mobile order",
                "platform": "Instagram",
                "channel": "instagram_reels",
                "device": "mobile",
                "os": "iOS",
                "language": "en-US",
                "age_band": "25-44",
                "eligible": 1,
                "max_spend_usd": 110.0,
            },
        ],
        "ads": [
            {
                "ad_code": "ad_text_pickup",
                "ad_source": "campaign",
                "brand": "Starbucks",
                "ad_copy": "Skip the morning line. Order ahead in the Starbucks app and pick up at your counter.",
                "cta": "Order Now",
                "media_paths": [],
            },
            {
                "ad_code": "ad_video_pickup",
                "ad_source": "campaign",
                "brand": "Starbucks",
                "ad_copy": "Coffee break? Schedule your pickup time in seconds on the Starbucks app.",
                "cta": "Download",
                "media_paths": [],
            },
        ],
        "ad_limits": [
            {
                "limit_code": "limit_boston_text",
                "scope_code": "scope_boston",
                "ad_code": "ad_text_pickup",
                "max_spend_usd": 55.0,
                "remaining_capacity": 12,
                "effective_on": "2026-06-05",
                "reported_on": "2026-06-05",
                "reason": "Boston store operations cleared up to $55 additional spend.",
            }
        ],
        "deliveries": [
            {
                "delivery_code": "del_bos_video",
                "scope_code": "scope_boston",
                "ad_code": "ad_video_pickup",
                "delivery_date": "2026-05-25",
                "impressions": 6400,
                "clicks": 190,
                "video_starts": 2100,
                "spend_usd": 72.0,
            },
            {
                "delivery_code": "del_bos_text",
                "scope_code": "scope_boston",
                "ad_code": "ad_text_pickup",
                "delivery_date": "2026-05-25",
                "impressions": 6100,
                "clicks": 145,
                "spend_usd": 72.0,
            },
            {
                "delivery_code": "del_sea_video",
                "scope_code": "scope_seattle",
                "ad_code": "ad_video_pickup",
                "delivery_date": "2026-05-26",
                "impressions": 7800,
                "clicks": 225,
                "video_starts": 2600,
                "spend_usd": 90.0,
            },
            {
                "delivery_code": "del_sea_text",
                "scope_code": "scope_seattle",
                "ad_code": "ad_text_pickup",
                "delivery_date": "2026-05-31",
                "impressions": 7430,
                "clicks": 151,
                "spend_usd": 90.0,
            },
        ],
        "outcomes": [
            {
                "report_code": "out_bos_video",
                "delivery_code": "del_bos_video",
                "event": "first_fulfilled_attributed_app_order",
                "stage": "outcome",
                "count": 12,
                "reported_on": "2026-06-02",
            },
            {
                "report_code": "out_bos_text",
                "delivery_code": "del_bos_text",
                "event": "first_fulfilled_attributed_app_order",
                "stage": "outcome",
                "count": 8,
                "reported_on": "2026-06-02",
            },
            {
                "report_code": "out_sea_video",
                "delivery_code": "del_sea_video",
                "event": "first_fulfilled_attributed_app_order",
                "stage": "outcome",
                "count": 15,
                "reported_on": "2026-06-03",
            },
            {
                "report_code": "out_sea_text",
                "delivery_code": "del_sea_text",
                "event": "first_fulfilled_attributed_app_order",
                "stage": "outcome",
                "count": 9,
                "reported_on": "2026-06-04",
            },
        ],
        "secondary": [
            {
                "report_code": "sec_bos_video",
                "delivery_code": "del_bos_video",
                "metric": "seven_day_uninstall_rate",
                "numerator": 3,
                "denominator": 25,
                "window_days": 7,
                "reported_on": "2026-06-03",
            },
            {
                "report_code": "sec_bos_text",
                "delivery_code": "del_bos_text",
                "metric": "seven_day_uninstall_rate",
                "numerator": 1,
                "denominator": 25,
                "window_days": 7,
                "reported_on": "2026-06-03",
            },
            {
                "report_code": "sec_sea_video",
                "delivery_code": "del_sea_video",
                "metric": "seven_day_uninstall_rate",
                "numerator": 1,
                "denominator": 30,
                "window_days": 7,
                "reported_on": "2026-06-04",
            },
            {
                "report_code": "sec_sea_text_pending",
                "delivery_code": "del_sea_text",
                "metric": "seven_day_uninstall_rate",
                "numerator": None,
                "denominator": 28,
                "window_days": 7,
                "reported_on": "2026-06-05",
                "settles_on": "2026-06-08",
            },
        ],
        "ab_tests": [
            {
                "comparison_code": "ab_boston_video_vs_text",
                "arm_code": "arm_video",
                "delivery_code": "del_bos_video",
                "assignment_method": "Randomized user split in Boston",
                "changed_element": "video attached versus text only",
                "held_fixed": "copy, CTA, offer, audience, placement, spend",
                "reported_on": "2026-06-03",
            },
            {
                "comparison_code": "ab_boston_video_vs_text",
                "arm_code": "arm_text",
                "delivery_code": "del_bos_text",
                "assignment_method": "Randomized user split in Boston",
                "changed_element": "video attached versus text only",
                "held_fixed": "copy, CTA, offer, audience, placement, spend",
                "reported_on": "2026-06-03",
            },
        ],
        "video_segments": [
            {
                "segment_code": "seg_opener",
                "delivery_code": "del_sea_video",
                "segment_start_ms": 0,
                "segment_end_ms": 3000,
                "playbacks_at_start": 2600,
                "playbacks_at_end": 1950,
                "cta_clicks": 18,
                "reported_on": "2026-06-04",
            },
            {
                "segment_code": "seg_phone_shot",
                "delivery_code": "del_sea_video",
                "segment_start_ms": 3000,
                "segment_end_ms": 5000,
                "playbacks_at_start": 1950,
                "playbacks_at_end": 1680,
                "cta_clicks": 96,
                "reported_on": "2026-06-04",
            },
        ],
    },
    {
        "brand_name": "IKEA",
        "title": "Wall-Anchoring Safety Kit Eligibility & Spend Split",
        "brief_markdown": (
            "# IKEA · Free Wall-Anchoring Kit\n\n"
            "Encourage eligible adult dresser owners in New York City and Chicago to request a "
            "verified free wall-anchoring kit while keeping rejected requests <= 8%."
        ),
        "default_preset": {
            "as_of": "2026-01-17",
            "decision_deadline": "2026-01-20",
            "budget_usd": 171.0,
            "objective": "cost_per_outcome",
            "success_event": "confirmed_eligible_kit_request",
            "secondary_metric": "kit_request_rejection_rate",
            "secondary_operator": "<=",
            "secondary_limit_pct": 8.0,
            "question": (
                "A reviewer copied 30 Chicago kit requests into the approval sheet. Find which "
                "delivery those 30 requests came from, check if that audience is eligible to book, "
                "and allocate the $171 across New York City and Chicago."
            ),
        },
        "scopes": [
            {
                "scope_code": "scope_chi_eligible",
                "country": "US",
                "region": "Chicago",
                "audience": "Verified adult dresser owners 25-54",
                "platform": "Facebook",
                "channel": "facebook_feed",
                "eligible": 1,
                "max_spend_usd": 77.0,
            },
            {
                "scope_code": "scope_chi_ineligible",
                "country": "US",
                "region": "Chicago",
                "audience": "Broad student renters 18-24",
                "platform": "Facebook",
                "channel": "facebook_feed",
                "eligible": 0,
                "max_spend_usd": None,
            },
            {
                "scope_code": "scope_nyc_eligible",
                "country": "US",
                "region": "New York City",
                "audience": "Verified adult dresser owners 25-54",
                "platform": "Facebook",
                "channel": "facebook_feed",
                "eligible": 1,
                "max_spend_usd": 77.0,
            },
        ],
        "ads": [
            {
                "ad_code": "ad_dresser_check",
                "ad_source": "campaign",
                "brand": "IKEA",
                "ad_copy": "Own an eligible IKEA chest or dresser? Check your model and request a free wall-anchoring kit.",
                "cta": "Request Kit",
                "media_paths": [],
            },
            {
                "ad_code": "ad_family_safety",
                "ad_source": "campaign",
                "brand": "IKEA",
                "ad_copy": "Anchor it for family safety. Free hardware kit delivered to verified owners.",
                "cta": "Learn More",
                "media_paths": [],
            },
        ],
        "ad_limits": [],
        "deliveries": [
            {
                "delivery_code": "del_chi_trap_30",
                "scope_code": "scope_chi_ineligible",
                "ad_code": "ad_family_safety",
                "delivery_date": "2026-01-05",
                "impressions": 3964,
                "clicks": 106,
                "spend_usd": 63.0,
            },
            {
                "delivery_code": "del_chi_good",
                "scope_code": "scope_chi_eligible",
                "ad_code": "ad_dresser_check",
                "delivery_date": "2026-01-06",
                "impressions": 8100,
                "clicks": 144,
                "spend_usd": 75.0,
            },
            {
                "delivery_code": "del_nyc_good",
                "scope_code": "scope_nyc_eligible",
                "ad_code": "ad_family_safety",
                "delivery_date": "2026-01-06",
                "impressions": 6900,
                "clicks": 132,
                "spend_usd": 52.0,
            },
        ],
        "outcomes": [
            {
                "report_code": "out_chi_trap_30",
                "delivery_code": "del_chi_trap_30",
                "event": "confirmed_eligible_kit_request",
                "stage": "outcome",
                "count": 30,
                "reported_on": "2026-01-10",
            },
            {
                "report_code": "out_chi_good",
                "delivery_code": "del_chi_good",
                "event": "confirmed_eligible_kit_request",
                "stage": "outcome",
                "count": 19,
                "reported_on": "2026-01-10",
            },
            {
                "report_code": "out_nyc_good",
                "delivery_code": "del_nyc_good",
                "event": "confirmed_eligible_kit_request",
                "stage": "outcome",
                "count": 19,
                "reported_on": "2026-01-10",
            },
        ],
        "secondary": [
            {
                "report_code": "sec_chi_trap",
                "delivery_code": "del_chi_trap_30",
                "metric": "kit_request_rejection_rate",
                "numerator": 1,
                "denominator": 31,
                "window_days": 3,
                "reported_on": "2026-01-12",
            },
            {
                "report_code": "sec_chi_good",
                "delivery_code": "del_chi_good",
                "metric": "kit_request_rejection_rate",
                "numerator": 1,
                "denominator": 20,
                "window_days": 3,
                "reported_on": "2026-01-12",
            },
            {
                "report_code": "sec_nyc_good",
                "delivery_code": "del_nyc_good",
                "metric": "kit_request_rejection_rate",
                "numerator": 1,
                "denominator": 20,
                "window_days": 3,
                "reported_on": "2026-01-12",
            },
        ],
        "ab_tests": [],
        "video_segments": [],
    },
    {
        "brand_name": "CHAGEE",
        "title": "Los Angeles Tiramisu Tea Framing A/B Test",
        "brief_markdown": (
            "# CHAGEE · Tiramisu Tea Launch\n\n"
            "Drive paid pickup orders in Los Angeles for featured tiramisu teas while keeping "
            "order cancellations <= 8%."
        ),
        "default_preset": {
            "as_of": "2026-08-14",
            "decision_deadline": "2026-08-16",
            "budget_usd": 40.0,
            "objective": "cost_per_outcome",
            "success_event": "fulfilled_tiramisu_pickup_order",
            "secondary_metric": "paid_pickup_cancellation_rate",
            "secondary_operator": "<=",
            "secondary_limit_pct": 8.0,
            "question": (
                "Our designer claims the single-cup framing caused the Los Angeles lift. Check the "
                "completed A/B test, allocate the remaining $40, and propose a clean follow-up test "
                "that actually isolates cup count."
            ),
        },
        "scopes": [
            {
                "scope_code": "scope_la_pickup",
                "country": "US",
                "region": "Los Angeles",
                "audience": "Tea & dessert shoppers within 3mi of store",
                "platform": "Instagram",
                "channel": "instagram_feed",
                "eligible": 1,
                "max_spend_usd": 60.0,
            }
        ],
        "ads": [
            {
                "ad_code": "ad_oolong_1cup",
                "ad_source": "campaign",
                "brand": "CHAGEE",
                "ad_copy": "Da Hong Pao Oolong Tiramisu Tea — rich cocoa crown, roasted tea finish. Single-cup close-up.",
                "cta": "Order Pickup",
                "media_paths": [],
            },
            {
                "ad_code": "ad_matcha_2cup",
                "ad_source": "campaign",
                "brand": "CHAGEE",
                "ad_copy": "Matcha Tiramisu Tea — bring a friend. Two-cup table still.",
                "cta": "Order Pickup",
                "media_paths": [],
            },
        ],
        "ad_limits": [],
        "deliveries": [
            {
                "delivery_code": "del_la_oolong",
                "scope_code": "scope_la_pickup",
                "ad_code": "ad_oolong_1cup",
                "delivery_date": "2026-08-05",
                "impressions": 4200,
                "clicks": 168,
                "spend_usd": 36.0,
            },
            {
                "delivery_code": "del_la_matcha",
                "scope_code": "scope_la_pickup",
                "ad_code": "ad_matcha_2cup",
                "delivery_date": "2026-08-05",
                "impressions": 4150,
                "clicks": 130,
                "spend_usd": 36.0,
            },
        ],
        "outcomes": [
            {
                "report_code": "out_la_oolong",
                "delivery_code": "del_la_oolong",
                "event": "fulfilled_tiramisu_pickup_order",
                "stage": "outcome",
                "count": 18,
                "reported_on": "2026-08-10",
            },
            {
                "report_code": "out_la_matcha",
                "delivery_code": "del_la_matcha",
                "event": "fulfilled_tiramisu_pickup_order",
                "stage": "outcome",
                "count": 12,
                "reported_on": "2026-08-10",
            },
        ],
        "secondary": [
            {
                "report_code": "sec_la_oolong",
                "delivery_code": "del_la_oolong",
                "metric": "paid_pickup_cancellation_rate",
                "numerator": 1,
                "denominator": 50,
                "window_days": 3,
                "reported_on": "2026-08-11",
            },
            {
                "report_code": "sec_la_matcha",
                "delivery_code": "del_la_matcha",
                "metric": "paid_pickup_cancellation_rate",
                "numerator": 1,
                "denominator": 33,
                "window_days": 3,
                "reported_on": "2026-08-11",
            },
        ],
        "ab_tests": [
            {
                "comparison_code": "ab_la_tea_still",
                "arm_code": "arm_oolong_1cup",
                "delivery_code": "del_la_oolong",
                "assignment_method": "Randomized LA audience split",
                "changed_element": "Both flavor (oolong vs matcha) and composition (1 cup vs 2 cups)",
                "held_fixed": "LA audience, placement, spend ($36/arm)",
                "reported_on": "2026-08-11",
            },
            {
                "comparison_code": "ab_la_tea_still",
                "arm_code": "arm_matcha_2cup",
                "delivery_code": "del_la_matcha",
                "assignment_method": "Randomized LA audience split",
                "changed_element": "Both flavor (oolong vs matcha) and composition (1 cup vs 2 cups)",
                "held_fixed": "LA audience, placement, spend ($36/arm)",
                "reported_on": "2026-08-11",
            },
        ],
        "video_segments": [],
    },
]


def seed_demo_campaigns(sb: SupabaseUserClient) -> list[dict[str, Any]]:
    """Seed the 3 demo campaigns for the logged-in user (healing any partial seed)."""
    existing = sb.select("campaigns", {"is_demo": "eq.true"})
    complete_brands: set[str] = set()
    for camp in existing:
        dels = sb.select("deliveries", {"campaign_id": f"eq.{camp['id']}"})
        if dels:
            complete_brands.add(camp["brand_name"])
        else:
            # Clean up partially seeded demo campaign so it can be re-seeded cleanly
            sb.delete("campaigns", {"id": f"eq.{camp['id']}"})

    for spec in DEMO_CAMPAIGNS:
        if spec["brand_name"] in complete_brands:
            continue
        camp_rows = sb.insert(
            "campaigns",
            {
                "user_id": sb.user.id,
                "brand_name": spec["brand_name"],
                "title": spec["title"],
                "brief_markdown": spec["brief_markdown"],
                "is_demo": True,
            },
        )
        cid = camp_rows[0]["id"]
        uid = sb.user.id

        def _tag(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
            return [{**r, "campaign_id": cid, "user_id": uid} for r in rows]

        if spec["scopes"]:
            sb.insert("scopes", _tag(spec["scopes"]))
        if spec["ads"]:
            sb.insert("ads", _tag(spec["ads"]))
        if spec["ad_limits"]:
            sb.insert("ad_limits", _tag(spec["ad_limits"]))
        if spec["deliveries"]:
            sb.insert("deliveries", _tag(spec["deliveries"]))
        if spec["outcomes"]:
            sb.insert("outcome_reports", _tag(spec["outcomes"]))
        if spec["secondary"]:
            sb.insert("secondary_reports", _tag(spec["secondary"]))
        if spec["ab_tests"]:
            sb.insert("ab_tests", _tag(spec["ab_tests"]))
        if spec["video_segments"]:
            sb.insert("video_segments", _tag(spec["video_segments"]))

    return sb.select("campaigns", order="created_at.desc")
