"""CSV bulk importer and blank template generator for custom user campaigns."""

from __future__ import annotations

import csv
import io
from typing import Any, Optional

CSV_TEMPLATES: dict[str, tuple[list[str], list[list[str]]]] = {
    "scopes": (
        ["scope_code", "country", "region", "audience", "platform", "channel", "eligible", "max_spend_usd"],
        [["scope_us_ny", "US", "New York", "Adults 25-44", "Instagram", "instagram_feed", "1", "150.0"]],
    ),
    "ads": (
        ["ad_code", "brand", "ad_source", "ad_copy", "cta"],
        [["ad_hero_v1", "MyBrand", "campaign", "Get 20% off your first order today!", "Shop Now"]],
    ),
    "deliveries": (
        ["delivery_code", "scope_code", "ad_code", "delivery_date", "impressions", "clicks", "spend_usd"],
        [["del_01", "scope_us_ny", "ad_hero_v1", "2026-06-01", "5000", "180", "60.0"]],
    ),
    "outcome_reports": (
        ["report_code", "delivery_code", "event", "stage", "count", "reported_on", "settles_on"],
        [["out_01", "del_01", "fulfilled_order", "outcome", "15", "2026-06-04", ""]],
    ),
    "secondary_reports": (
        ["report_code", "delivery_code", "metric", "numerator", "denominator", "window_days", "reported_on", "settles_on"],
        [["sec_01", "del_01", "return_rate", "1", "20", "7", "2026-06-04", ""]],
    ),
    "ad_limits": (
        ["limit_code", "scope_code", "ad_code", "max_spend_usd", "remaining_capacity", "effective_on", "reported_on", "reason"],
        [["lim_01", "scope_us_ny", "ad_hero_v1", "120.0", "", "2026-06-04", "2026-06-04", "Approved market cap"]],
    ),
}


def _opt_int(val: Optional[str]) -> Optional[int]:
    if val is None or val.strip() == "":
        return None
    return int(float(val.strip()))


def _opt_float(val: Optional[str]) -> Optional[float]:
    if val is None or val.strip() == "":
        return None
    return float(val.strip())


def _opt_str(val: Optional[str]) -> Optional[str]:
    if val is None or val.strip() == "":
        return None
    return val.strip()


def generate_template_csv(kind: str) -> str:
    if kind not in CSV_TEMPLATES:
        raise ValueError(f"Unknown CSV template kind '{kind}'. Valid kinds: {sorted(CSV_TEMPLATES)}")
    headers, sample_rows = CSV_TEMPLATES[kind]
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(headers)
    writer.writerows(sample_rows)
    return buf.getvalue()


def parse_uploaded_csv(
    kind: str, csv_text: str, campaign_id: str, user_id: str
) -> tuple[str, str, list[dict[str, Any]]]:
    """Validate and convert CSV text into (table_name, on_conflict_cols, rows)."""
    if kind not in CSV_TEMPLATES:
        raise ValueError(f"Unsupported CSV kind '{kind}'. Expected one of {sorted(CSV_TEMPLATES)}")

    required_headers = CSV_TEMPLATES[kind][0]
    reader = csv.DictReader(io.StringIO(csv_text.strip()))
    if not reader.fieldnames:
        raise ValueError("Uploaded CSV file is empty.")
    missing = [h for h in required_headers if h not in reader.fieldnames]
    if missing:
        raise ValueError(f"Missing required CSV column(s) for '{kind}': {missing}")

    parsed: list[dict[str, Any]] = []
    for idx, row in enumerate(reader, start=2):
        base = {"campaign_id": campaign_id, "user_id": user_id}
        try:
            if kind == "scopes":
                parsed.append(
                    {
                        **base,
                        "scope_code": row["scope_code"].strip(),
                        "country": row["country"].strip(),
                        "region": _opt_str(row.get("region")),
                        "audience": row["audience"].strip(),
                        "platform": row["platform"].strip(),
                        "channel": row["channel"].strip(),
                        "eligible": _opt_int(row.get("eligible")) if _opt_str(row.get("eligible")) else 1,
                        "max_spend_usd": _opt_float(row.get("max_spend_usd")),
                    }
                )
            elif kind == "ads":
                parsed.append(
                    {
                        **base,
                        "ad_code": row["ad_code"].strip(),
                        "brand": row["brand"].strip(),
                        "ad_source": (_opt_str(row.get("ad_source")) or "campaign"),
                        "ad_copy": _opt_str(row.get("ad_copy")),
                        "cta": _opt_str(row.get("cta")),
                    }
                )
            elif kind == "deliveries":
                parsed.append(
                    {
                        **base,
                        "delivery_code": row["delivery_code"].strip(),
                        "scope_code": row["scope_code"].strip(),
                        "ad_code": row["ad_code"].strip(),
                        "delivery_date": row["delivery_date"].strip(),
                        "impressions": int(float(row["impressions"])),
                        "clicks": int(float(row["clicks"])),
                        "spend_usd": float(row["spend_usd"]),
                    }
                )
            elif kind == "outcome_reports":
                parsed.append(
                    {
                        **base,
                        "report_code": row["report_code"].strip(),
                        "delivery_code": row["delivery_code"].strip(),
                        "event": row["event"].strip(),
                        "stage": (_opt_str(row.get("stage")) or "outcome"),
                        "count": _opt_int(row.get("count")),
                        "reported_on": row["reported_on"].strip(),
                        "settles_on": _opt_str(row.get("settles_on")),
                    }
                )
            elif kind == "secondary_reports":
                parsed.append(
                    {
                        **base,
                        "report_code": row["report_code"].strip(),
                        "delivery_code": row["delivery_code"].strip(),
                        "metric": row["metric"].strip(),
                        "numerator": _opt_int(row.get("numerator")),
                        "denominator": _opt_int(row.get("denominator")),
                        "window_days": _opt_int(row.get("window_days")) or 7,
                        "reported_on": row["reported_on"].strip(),
                        "settles_on": _opt_str(row.get("settles_on")),
                    }
                )
            elif kind == "ad_limits":
                parsed.append(
                    {
                        **base,
                        "limit_code": row["limit_code"].strip(),
                        "scope_code": row["scope_code"].strip(),
                        "ad_code": row["ad_code"].strip(),
                        "max_spend_usd": _opt_float(row.get("max_spend_usd")),
                        "remaining_capacity": _opt_int(row.get("remaining_capacity")),
                        "effective_on": row["effective_on"].strip(),
                        "reported_on": row["reported_on"].strip(),
                        "reason": _opt_str(row.get("reason")) or "",
                    }
                )
        except Exception as exc:
            raise ValueError(f"Invalid value on CSV line {idx}: {exc}") from exc

    if not parsed:
        raise ValueError("CSV contains headers only (no data rows).")

    conflict_map = {
        "scopes": "campaign_id,scope_code",
        "ads": "campaign_id,ad_code",
        "deliveries": "campaign_id,delivery_code",
        "outcome_reports": "campaign_id,report_code",
        "secondary_reports": "campaign_id,report_code",
        "ad_limits": "campaign_id,limit_code",
    }
    return kind, conflict_map[kind], parsed
