"""Deterministic tests for AI Marketing Copilot backend (no network, no Gemini calls)."""

from __future__ import annotations

import uuid
from typing import Any, Optional

import pytest
from fastapi.testclient import TestClient

from app.engine.budget_optimizer import (
    enforce_financial_constraints,
    optimize_budget,
    validate_plan_financials,
)
from app.engine.models import MarketingRequest
from app.engine.schemas import AllocationItem, CampaignPlanOutput, ScopeRef
from app.main import app
from app.services.csv_importer import generate_template_csv, parse_uploaded_csv
from app.services.demo_seeder import DEMO_CAMPAIGNS
from app.services.supabase_loader import assemble_case_evidence
from app.supabase_rest import CurrentUser, get_supabase_client


# ---------------------------------------------------------------------------
# Shared synthetic campaign
# ---------------------------------------------------------------------------

CAMPAIGN = {"id": "camp_1", "brand_name": "TestBrand", "title": "Spring Push", "brief_markdown": ""}


def _request(budget: float = 150.0, as_of: str = "2026-04-12") -> MarketingRequest:
    return MarketingRequest(
        case_id="case_test",
        campaign_id="camp_1",
        question="Allocate budget across eligible placements.",
        as_of=as_of,
        decision_deadline="2026-04-20",
        budget_usd=budget,
        objective="cost_per_outcome",
        success_event="purchase",
        secondary_metric="refund_rate",
        secondary_operator="<=",
        secondary_limit_pct=8.0,
    )


def _rows() -> dict[str, list[dict[str, Any]]]:
    return {
        "scopes": [
            {"scope_code": "sc_a", "country": "US", "audience": "A", "platform": "Instagram",
             "channel": "feed", "eligible": 1, "max_spend_usd": 100.0},
            {"scope_code": "sc_b", "country": "US", "audience": "B", "platform": "Instagram",
             "channel": "feed", "eligible": 1, "max_spend_usd": 200.0},
        ],
        "ads": [
            {"ad_code": "ad_1", "brand": "TestBrand", "ad_source": "campaign",
             "media_paths": ["u/c/ad_1_hero.jpg", "u/c/ad_1_clip.mp4"]},
            {"ad_code": "ad_2", "brand": "TestBrand", "ad_source": "campaign", "media_paths": []},
        ],
        "limits": [],
        "deliveries": [
            {"delivery_code": "del_1", "scope_code": "sc_a", "ad_code": "ad_1",
             "delivery_date": "2026-04-01", "impressions": 5000, "clicks": 200, "spend_usd": 100.0},
            {"delivery_code": "del_2", "scope_code": "sc_b", "ad_code": "ad_2",
             "delivery_date": "2026-04-01", "impressions": 5000, "clicks": 260, "spend_usd": 100.0},
            # Future delivery: must never leak into analysis
            {"delivery_code": "del_future", "scope_code": "sc_b", "ad_code": "ad_1",
             "delivery_date": "2026-04-20", "impressions": 9000, "clicks": 900, "spend_usd": 10.0},
        ],
        "outcomes": [
            # Duplicate snapshots: the latest (out_1b, count=10) must win
            {"report_code": "out_1a", "delivery_code": "del_1", "event": "purchase", "stage": "outcome",
             "count": 5, "reported_on": "2026-04-05", "settles_on": "2026-04-05"},
            {"report_code": "out_1b", "delivery_code": "del_1", "event": "purchase", "stage": "outcome",
             "count": 10, "reported_on": "2026-04-08", "settles_on": "2026-04-08"},
            # Report published after cutoff: must be ignored
            {"report_code": "out_1c", "delivery_code": "del_1", "event": "purchase", "stage": "outcome",
             "count": 99, "reported_on": "2026-04-15", "settles_on": "2026-04-15"},
            {"report_code": "out_2", "delivery_code": "del_2", "event": "purchase", "stage": "outcome",
             "count": 4, "reported_on": "2026-04-08", "settles_on": "2026-04-08"},
            {"report_code": "fun_1", "delivery_code": "del_1", "event": "add_to_cart", "stage": "funnel",
             "count": 40, "reported_on": "2026-04-08", "settles_on": "2026-04-08"},
        ],
        "secondary": [
            {"report_code": "sec_1", "delivery_code": "del_1", "metric": "refund_rate",
             "numerator": 1, "denominator": 20, "window_days": 7, "reported_on": "2026-04-08"},
            {"report_code": "sec_2", "delivery_code": "del_2", "metric": "refund_rate",
             "numerator": 4, "denominator": 20, "window_days": 7, "reported_on": "2026-04-08"},
        ],
    }


def _evidence(budget: float = 150.0, rows: Optional[dict[str, list[dict[str, Any]]]] = None):
    r = rows or _rows()
    return assemble_case_evidence(
        campaign_row=CAMPAIGN,
        scope_rows=r["scopes"],
        ad_rows=r["ads"],
        limit_rows=r["limits"],
        delivery_rows=r["deliveries"],
        outcome_rows=r["outcomes"],
        secondary_rows=r["secondary"],
        ab_rows=[],
        video_rows=[],
        request=_request(budget),
    )


# ---------------------------------------------------------------------------
# Evidence assembly
# ---------------------------------------------------------------------------

def test_future_deliveries_and_reports_are_excluded():
    ev = _evidence()
    ids = {d.delivery_id for d in ev.deliveries}
    assert ids == {"del_1", "del_2"}
    report_ids = {o.report_id for d in ev.deliveries for o in d.outcome_reports}
    assert "out_1c" not in report_ids


def test_latest_snapshot_wins_and_funnel_is_separate():
    ev = _evidence()
    del_1 = next(d for d in ev.deliveries if d.delivery_id == "del_1")
    assert [o.report_id for o in del_1.outcome_reports] == ["out_1b"]
    assert del_1.outcome_reports[0].count == 10
    assert [f.event for f in del_1.funnel_reports] == ["add_to_cart"]


def test_multiple_media_paths_are_parsed():
    ev = _evidence()
    ad_1 = next(a for a in ev.ads if a.ad_id == "ad_1")
    types = sorted(m.media_type for m in ad_1.media_files)
    assert types == ["image", "video"]


def test_unsettled_outcome_is_pending_with_null_count():
    rows = _rows()
    rows["outcomes"].append(
        {"report_code": "out_2_late", "delivery_code": "del_2", "event": "purchase", "stage": "outcome",
         "count": 30, "reported_on": "2026-04-10", "settles_on": "2026-04-18"}
    )
    ev = _evidence(rows=rows)
    del_2 = next(d for d in ev.deliveries if d.delivery_id == "del_2")
    snap = del_2.outcome_reports[0]
    assert snap.report_id == "out_2_late"
    assert snap.status == "pending"
    assert snap.count is None


def test_zero_denominator_secondary_is_unavailable():
    rows = _rows()
    rows["secondary"][0]["denominator"] = 0
    ev = _evidence(rows=rows)
    del_1 = next(d for d in ev.deliveries if d.delivery_id == "del_1")
    assert del_1.secondary_reports[0].status == "unavailable"
    assert del_1.secondary_reports[0].rate_pct is None


# ---------------------------------------------------------------------------
# Budget engine
# ---------------------------------------------------------------------------

def _alloc_totals(allocs: list[AllocationItem]) -> dict[tuple[str, str], float]:
    return {(a.ad_variant_id, a.scope.scope_id): a.allocation_usd for a in allocs}


def test_budget_respects_scope_cap_and_secondary_guardrail():
    ev = _evidence(budget=150.0)
    opt = optimize_budget(ev)
    totals = _alloc_totals(opt.allocations)
    # ad_2 breaches refund_rate (20% > 8%) so it must receive nothing
    assert ("ad_2", "sc_b") not in totals
    # ad_1 is capped by sc_a.max_spend_usd = 100
    assert totals.get(("ad_1", "sc_a"), 0.0) <= 100.0 + 1e-6
    # Arithmetic must close exactly
    assert round(sum(totals.values()) + opt.unallocated_budget_usd, 2) == 150.0
    assert opt.unallocated_budget_usd >= 50.0 - 1e-6


def test_zero_budget_allocates_nothing():
    opt = optimize_budget(_evidence(budget=0.0))
    assert opt.allocations == []
    assert opt.unallocated_budget_usd == 0.0


def test_no_confirmed_evidence_keeps_budget_unallocated():
    rows = _rows()
    rows["outcomes"] = []
    opt = optimize_budget(_evidence(budget=120.0, rows=rows))
    assert opt.allocations == []
    assert opt.unallocated_budget_usd == 120.0


def test_ad_limit_max_spend_caps_allocation():
    rows = _rows()
    rows["limits"] = [
        {"limit_code": "lim_1", "scope_code": "sc_a", "ad_code": "ad_1", "max_spend_usd": 40.0,
         "remaining_capacity": None, "effective_on": "2026-04-10", "reported_on": "2026-04-10", "reason": "cap"},
        # Future limit must not apply yet
        {"limit_code": "lim_2", "scope_code": "sc_a", "ad_code": "ad_1", "max_spend_usd": 5.0,
         "remaining_capacity": None, "effective_on": "2026-04-16", "reported_on": "2026-04-10", "reason": "later"},
    ]
    ev = _evidence(budget=150.0, rows=rows)
    assert [l.limit_id for l in ev.active_ad_limits] == ["lim_1"]
    assert [l.limit_id for l in ev.upcoming_ad_limits] == ["lim_2"]
    opt = optimize_budget(ev)
    assert _alloc_totals(opt.allocations).get(("ad_1", "sc_a"), 0.0) <= 40.0 + 1e-6


def test_zero_remaining_capacity_blocks_allocation():
    rows = _rows()
    rows["limits"] = [
        {"limit_code": "lim_1", "scope_code": "sc_a", "ad_code": "ad_1", "max_spend_usd": None,
         "remaining_capacity": 0, "effective_on": "2026-04-10", "reported_on": "2026-04-10", "reason": "full"},
    ]
    opt = optimize_budget(_evidence(budget=150.0, rows=rows))
    assert ("ad_1", "sc_a") not in _alloc_totals(opt.allocations)


def test_guardrail_rejects_and_corrects_bad_llm_plan():
    ev = _evidence(budget=150.0)
    bad_plan = CampaignPlanOutput(
        case_id="case_test",
        allocations_json=[
            AllocationItem(ad_variant_id="ad_2", scope=ScopeRef(scope_id="sc_b"), allocation_usd=150.0)
        ],
        unallocated_budget_usd=0.0,
        rationale="LLM tried to fund the high-refund ad.",
    )
    violations = validate_plan_financials(bad_plan, ev)
    assert violations, "Expected the guardrail to flag the high-refund allocation"
    fixed, corrected = enforce_financial_constraints(bad_plan, ev)
    assert corrected
    assert validate_plan_financials(fixed, ev) == []
    assert ("ad_2", "sc_b") not in _alloc_totals(fixed.allocations_json)


# ---------------------------------------------------------------------------
# CSV importer
# ---------------------------------------------------------------------------

def test_csv_template_round_trip():
    text = generate_template_csv("deliveries")
    table, conflict, rows = parse_uploaded_csv("deliveries", text, "camp_1", "user_1")
    assert table == "deliveries"
    assert conflict == "campaign_id,delivery_code"
    assert rows[0]["spend_usd"] == 60.0 and rows[0]["user_id"] == "user_1"


def test_csv_missing_column_raises():
    with pytest.raises(ValueError, match="Missing required CSV column"):
        parse_uploaded_csv("scopes", "scope_code,country\nsc,US\n", "camp_1", "user_1")


def test_csv_unknown_kind_raises():
    with pytest.raises(ValueError):
        generate_template_csv("not_a_table")


# ---------------------------------------------------------------------------
# FastAPI endpoints with in-memory Supabase fake
# ---------------------------------------------------------------------------

class FakeSupabase:
    """Minimal in-memory stand-in for SupabaseUserClient (PostgREST eq-filters only)."""

    def __init__(self) -> None:
        self.user = CurrentUser(id="user_test", email="t@example.com", access_token="tok")
        self.tables: dict[str, list[dict[str, Any]]] = {}

    @staticmethod
    def _match(row: dict[str, Any], filters: Optional[dict[str, str]]) -> bool:
        for col, expr in (filters or {}).items():
            if not expr.startswith("eq."):
                continue
            want = expr[3:]
            have = row.get(col)
            have_s = str(have).lower() if isinstance(have, bool) else str(have)
            if have_s != want:
                return False
        return True

    def select(self, table, filters=None, order=None):
        return [r for r in self.tables.get(table, []) if self._match(r, filters)]

    def insert(self, table, payload, upsert=False, on_conflict=None):
        items = payload if isinstance(payload, list) else [payload]
        out = []
        for item in items:
            row = {"id": str(uuid.uuid4()), "created_at": "2026-12-13T00:00:00Z", "media_paths": [], **item}
            self.tables.setdefault(table, []).append(row)
            out.append(row)
        return out

    def update(self, table, filters, payload):
        out = []
        for r in self.tables.get(table, []):
            if self._match(r, filters):
                r.update(payload)
                out.append(r)
        return out

    def delete(self, table, filters):
        self.tables[table] = [r for r in self.tables.get(table, []) if not self._match(r, filters)]

    def upload_media(self, storage_path, file_bytes, content_type):
        return storage_path

    def download_media(self, storage_path):
        return None


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)  # force deterministic fallback, no network
    fake = FakeSupabase()
    app.dependency_overrides[get_supabase_client] = lambda: fake
    with TestClient(app) as c:
        c.fake = fake  # type: ignore[attr-defined]
        yield c
    app.dependency_overrides.clear()


def test_health_and_presets(client):
    assert client.get("/api/health").json()["status"] == "ok"
    presets = client.get("/api/demo/presets").json()["presets"]
    assert set(presets) == {spec["brand_name"] for spec in DEMO_CAMPAIGNS}


def test_template_endpoint(client):
    resp = client.get("/api/templates/scopes")
    assert resp.status_code == 200 and resp.text.startswith("scope_code,")
    assert client.get("/api/templates/bogus").status_code == 400


def test_unauthenticated_request_is_rejected():
    app.dependency_overrides.clear()
    with TestClient(app) as c:
        assert c.get("/api/campaigns").status_code == 401


def test_campaign_crud(client):
    created = client.post(
        "/api/campaigns", json={"brand_name": "B", "title": "T", "brief_markdown": "x"}
    ).json()["campaign"]
    cid = created["id"]
    patched = client.patch(f"/api/campaigns/{cid}", json={"title": "T2"}).json()["campaign"]
    assert patched["title"] == "T2"
    assert len(client.get("/api/campaigns").json()["campaigns"]) == 1
    client.delete(f"/api/campaigns/{cid}")
    assert client.get("/api/campaigns").json()["campaigns"] == []


@pytest.mark.parametrize("spec", DEMO_CAMPAIGNS, ids=[s["brand_name"] for s in DEMO_CAMPAIGNS])
def test_demo_seed_then_run_decision_end_to_end(client, spec):
    camps = client.post("/api/demo/seed").json()["campaigns"]
    assert len(camps) == len(DEMO_CAMPAIGNS)
    # Seeding twice must not duplicate demo campaigns
    assert len(client.post("/api/demo/seed").json()["campaigns"]) == len(DEMO_CAMPAIGNS)

    camp = next(c for c in camps if c["brand_name"] == spec["brand_name"])
    preset = spec["default_preset"]
    body = {"campaign_id": camp["id"], **preset}
    resp = client.post("/api/decisions/run", json=body)
    assert resp.status_code == 200, resp.text
    data = resp.json()

    plan = CampaignPlanOutput.model_validate(data["plan"])
    total = round(sum(a.allocation_usd for a in plan.allocations_json) + plan.unallocated_budget_usd, 2)
    assert total == round(preset["budget_usd"], 2)
    assert all(a.allocation_usd > 0 for a in plan.allocations_json)
    assert data["eval_summary"]["decision_ok"] is True
    assert data["eval_summary"]["verdict"] in ("PASS", "WARN")
    assert data["trace"]["status"] == "fallback"

    run_id = data["decision_run"]["id"]
    assert client.get(f"/api/decisions/{run_id}").status_code == 200
    csv_resp = client.get(f"/api/decisions/{run_id}/export-csv")
    assert csv_resp.status_code == 200
    assert csv_resp.text.splitlines()[0].startswith("case_id,allocations_json")


# ---------------------------------------------------------------------------
# Gemini resilience: overloaded primary model falls back to backup model
# ---------------------------------------------------------------------------

def test_overloaded_primary_model_switches_to_backup(monkeypatch):
    from app.engine import agent as agent_mod

    monkeypatch.setattr(agent_mod.time, "sleep", lambda *_: None)
    monkeypatch.setenv("GEMINI_FALLBACK_MODELS", "backup-model")
    calls: list[str] = []

    class _Models:
        def generate_content(self, model, contents, config):
            calls.append(model)
            if model == "primary-model":
                raise RuntimeError("503 UNAVAILABLE: model is experiencing high demand")
            return "ok-from-backup"

    class _Client:
        models = _Models()

    out = agent_mod._generate_with_retry(_Client(), "primary-model", ["hi"], config=None)
    assert out == "ok-from-backup"
    assert calls == ["primary-model"] * 3 + ["backup-model"]


def test_non_transient_error_does_not_switch_model(monkeypatch):
    from app.engine import agent as agent_mod

    calls: list[str] = []

    class _Models:
        def generate_content(self, model, contents, config):
            calls.append(model)
            raise RuntimeError("400 INVALID_ARGUMENT: bad request")

    class _Client:
        models = _Models()

    with pytest.raises(RuntimeError, match="INVALID_ARGUMENT"):
        agent_mod._generate_with_retry(_Client(), "primary-model", ["hi"], config=None)
    assert calls == ["primary-model"]


# ---------------------------------------------------------------------------
# PostgREST key normalization, broken-demo self-healing, and custom brand starter pack
# ---------------------------------------------------------------------------

def test_supabase_batch_insert_normalizes_mismatched_row_keys(monkeypatch):
    from app.config import Settings
    from app.supabase_rest import SupabaseUserClient

    captured_json: list[Any] = []

    class _Resp:
        status_code = 201
        text = "[]"

        def json(self):
            return captured_json[0]

    def _fake_post(url, headers=None, params=None, json=None, timeout=None):
        captured_json.append(json)
        return _Resp()

    monkeypatch.setattr("app.supabase_rest.httpx.post", _fake_post)
    sb = SupabaseUserClient(
        Settings("https://example.supabase.co", "anon", "", "gemini-3.5-flash-lite", []),
        CurrentUser(id="u1", email="u@example.com", access_token="tok"),
    )
    rows = sb.insert(
        "deliveries",
        [
            {"delivery_code": "d1", "video_starts": 2100, "spend_usd": 50.0},
            {"delivery_code": "d2", "spend_usd": 40.0},
        ],
    )
    assert len(rows) == 2
    assert set(rows[0].keys()) == set(rows[1].keys())
    assert rows[1]["video_starts"] is None


def test_demo_seed_repairs_broken_zero_delivery_demo(client):
    # Simulate a half-failed Starbucks demo row with 0 deliveries
    client.fake.insert(
        "campaigns",
        {
            "user_id": "user_test",
            "brand_name": "Starbucks",
            "title": "Broken Partial Seed",
            "brief_markdown": "",
            "is_demo": True,
        },
    )
    camps = client.post("/api/demo/seed").json()["campaigns"]
    assert len(camps) == 3
    sbux = next(c for c in camps if c["brand_name"] == "Starbucks")
    detail = client.get(f"/api/campaigns/{sbux['id']}").json()
    assert len(detail["deliveries"]) == 4


def test_custom_brand_starter_data_allocates_budget_and_generates_creatives_and_ab(client):
    created = client.post(
        "/api/campaigns",
        json={
            "brand_name": "Manish Footwear",
            "title": "Stock Clearance Sale",
            "brief_markdown": "",
            "seed_starter_data": True,
        },
    ).json()
    cid = created["campaign"]["id"]
    meta = created["starter_meta"]
    assert meta is not None

    run_resp = client.post(
        "/api/decisions/run",
        json={
            "campaign_id": cid,
            "question": "Allocate our $350 clearance budget across the best ads, suggest creative fixes, and propose our next A/B test.",
            "as_of": meta["recommended_as_of"],
            "decision_deadline": meta["recommended_deadline"],
            "budget_usd": 350.0,
            "objective": "cost_per_outcome",
            "success_event": meta["recommended_success_event"],
            "secondary_metric": meta["recommended_secondary_metric"],
            "secondary_operator": "<=",
            "secondary_limit_pct": meta["recommended_secondary_limit_pct"],
        },
    )
    assert run_resp.status_code == 200, run_resp.text
    plan = CampaignPlanOutput.model_validate(run_resp.json()["plan"])

    allocated_sum = round(sum(a.allocation_usd for a in plan.allocations_json), 2)
    assert allocated_sum == 300.0
    assert plan.unallocated_budget_usd == 50.0
    assert len(plan.allocations_json) == 3
    assert len(plan.creative_recommendations_json) >= 2
    assert any(c.status == "analyzed" for c in plan.comparisons_json)
    assert any(c.status == "proposed" for c in plan.comparisons_json)
