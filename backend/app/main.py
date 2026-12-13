"""FastAPI application for AI Marketing Copilot SaaS."""

from __future__ import annotations

import csv
import io
import uuid
from typing import Any, Literal, Optional

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from app.config import get_settings
from app.engine.agent import DEFAULT_AGENT_MODEL, run_saas_agent
from app.engine.evaluator import evaluate_decision
from app.engine.models import MarketingRequest, MediaAsset
from app.engine.schemas import OUTPUT_CSV_COLUMNS, CampaignPlanOutput
from app.services.csv_importer import generate_template_csv, parse_uploaded_csv
from app.services.demo_seeder import DEMO_CAMPAIGNS, seed_demo_campaigns
from app.services.starter_generator import generate_starter_campaign_data
from app.services.supabase_loader import load_evidence_from_supabase
from app.supabase_rest import SupabaseUserClient, get_supabase_client

settings = get_settings()

app = FastAPI(
    title="AI Marketing Copilot API",
    version="1.0.0",
    description="Multi-user SaaS API combining Python financial guardrails with Gemini marketing intelligence.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.frontend_origins or ["*"],
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class CampaignCreateInput(BaseModel):
    brand_name: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1)
    brief_markdown: str = ""
    seed_starter_data: bool = False


class CampaignUpdateInput(BaseModel):
    brand_name: Optional[str] = None
    title: Optional[str] = None
    brief_markdown: Optional[str] = None


class ScopeCreateInput(BaseModel):
    scope_code: str = Field(..., min_length=1)
    country: str = "US"
    region: Optional[str] = None
    audience: str = Field(..., min_length=1)
    platform: str = "Instagram"
    channel: str = "instagram_feed"
    eligible: int = Field(default=1, ge=0, le=1)
    max_spend_usd: Optional[float] = Field(default=None, ge=0.0)


class AdCreateInput(BaseModel):
    ad_code: str = Field(..., min_length=1)
    brand: str = Field(..., min_length=1)
    ad_source: Literal["campaign", "peer"] = "campaign"
    ad_copy: Optional[str] = None
    cta: Optional[str] = None


class DeliveryCreateInput(BaseModel):
    delivery_code: str = Field(..., min_length=1)
    scope_code: str = Field(..., min_length=1)
    ad_code: str = Field(..., min_length=1)
    delivery_date: str = Field(..., min_length=10)
    impressions: int = Field(default=0, ge=0)
    clicks: int = Field(default=0, ge=0)
    spend_usd: float = Field(..., ge=0.0)


class OutcomeCreateInput(BaseModel):
    report_code: str = Field(..., min_length=1)
    delivery_code: str = Field(..., min_length=1)
    event: str = Field(..., min_length=1)
    stage: Literal["funnel", "outcome"] = "outcome"
    count: Optional[int] = Field(default=None, ge=0)
    reported_on: str = Field(..., min_length=10)
    settles_on: Optional[str] = None


class SecondaryCreateInput(BaseModel):
    report_code: str = Field(..., min_length=1)
    delivery_code: str = Field(..., min_length=1)
    metric: str = Field(..., min_length=1)
    numerator: Optional[int] = Field(default=None, ge=0)
    denominator: Optional[int] = Field(default=None, ge=0)
    window_days: int = Field(default=7, ge=0)
    reported_on: str = Field(..., min_length=10)
    settles_on: Optional[str] = None


class AdLimitCreateInput(BaseModel):
    limit_code: str = Field(..., min_length=1)
    scope_code: str = Field(..., min_length=1)
    ad_code: str = Field(..., min_length=1)
    max_spend_usd: Optional[float] = Field(default=None, ge=0.0)
    remaining_capacity: Optional[int] = Field(default=None, ge=0)
    effective_on: str = Field(..., min_length=10)
    reported_on: str = Field(..., min_length=10)
    reason: str = ""


class DecisionRunInput(BaseModel):
    campaign_id: str
    question: str = Field(..., min_length=5)
    as_of: str = Field(..., min_length=10)
    decision_deadline: str = Field(..., min_length=10)
    budget_usd: float = Field(..., ge=0.0)
    objective: Literal["cost_per_outcome", "max_confirmed_outcomes", "net_value"] = "cost_per_outcome"
    success_event: str = Field(..., min_length=1)
    outcome_value_usd: Optional[float] = None
    incentive_cost_usd: Optional[float] = None
    secondary_metric: str = Field(..., min_length=1)
    secondary_operator: Literal["<=", ">=", "<", ">"] = "<="
    secondary_limit_pct: float
    model_name: Optional[str] = None


@app.get("/api/health")
def health_check() -> dict[str, Any]:
    s = get_settings()
    return {
        "status": "ok",
        "app": "AI Marketing Copilot",
        "supabase_configured": bool(s.supabase_url and s.supabase_anon_key),
        "default_gemini_configured": bool(s.gemini_api_key),
        "default_model": s.gemini_model,
    }


@app.get("/api/templates/{kind}", response_class=PlainTextResponse)
def download_csv_template(kind: str) -> PlainTextResponse:
    try:
        content = generate_template_csv(kind)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return PlainTextResponse(
        content=content,
        headers={"Content-Disposition": f'attachment; filename="{kind}_template.csv"'},
    )


@app.get("/api/demo/presets")
def get_demo_presets() -> dict[str, Any]:
    return {
        "presets": {
            spec["brand_name"]: spec["default_preset"] for spec in DEMO_CAMPAIGNS
        }
    }


@app.post("/api/demo/seed")
def seed_demos(sb: SupabaseUserClient = Depends(get_supabase_client)) -> dict[str, Any]:
    campaigns = seed_demo_campaigns(sb)
    return {"campaigns": campaigns}


@app.get("/api/campaigns")
def list_campaigns(sb: SupabaseUserClient = Depends(get_supabase_client)) -> dict[str, Any]:
    return {"campaigns": sb.select("campaigns", order="created_at.desc")}


@app.post("/api/campaigns")
def create_campaign(
    body: CampaignCreateInput, sb: SupabaseUserClient = Depends(get_supabase_client)
) -> dict[str, Any]:
    rows = sb.insert(
        "campaigns",
        {
            "user_id": sb.user.id,
            "brand_name": body.brand_name,
            "title": body.title,
            "brief_markdown": body.brief_markdown,
            "is_demo": False,
        },
    )
    camp = rows[0]
    starter_meta = None
    if body.seed_starter_data:
        starter_meta = generate_starter_campaign_data(sb, camp["id"])
        refreshed = sb.select("campaigns", {"id": f"eq.{camp['id']}"})
        if refreshed:
            camp = refreshed[0]
    return {"campaign": camp, "starter_meta": starter_meta}


@app.post("/api/campaigns/{campaign_id}/generate-starter-data")
def populate_campaign_starter_data(
    campaign_id: str, sb: SupabaseUserClient = Depends(get_supabase_client)
) -> dict[str, Any]:
    try:
        meta = generate_starter_campaign_data(sb, campaign_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"status": "populated", **meta}


@app.get("/api/campaigns/{campaign_id}")
def get_campaign_detail(
    campaign_id: str, sb: SupabaseUserClient = Depends(get_supabase_client)
) -> dict[str, Any]:
    camps = sb.select("campaigns", {"id": f"eq.{campaign_id}"})
    if not camps:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    f_camp = {"campaign_id": f"eq.{campaign_id}"}
    return {
        "campaign": camps[0],
        "scopes": sb.select("scopes", f_camp),
        "ads": sb.select("ads", f_camp),
        "ad_limits": sb.select("ad_limits", f_camp),
        "deliveries": sb.select("deliveries", f_camp),
        "outcome_reports": sb.select("outcome_reports", f_camp),
        "secondary_reports": sb.select("secondary_reports", f_camp),
        "ab_tests": sb.select("ab_tests", f_camp),
        "video_segments": sb.select("video_segments", f_camp),
    }


@app.patch("/api/campaigns/{campaign_id}")
def update_campaign(
    campaign_id: str,
    body: CampaignUpdateInput,
    sb: SupabaseUserClient = Depends(get_supabase_client),
) -> dict[str, Any]:
    patch_data = {k: v for k, v in body.model_dump().items() if v is not None}
    if not patch_data:
        camps = sb.select("campaigns", {"id": f"eq.{campaign_id}"})
        if not camps:
            raise HTTPException(status_code=404, detail="Campaign not found.")
        return {"campaign": camps[0]}
    rows = sb.update("campaigns", {"id": f"eq.{campaign_id}"}, patch_data)
    if not rows:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    return {"campaign": rows[0]}


@app.delete("/api/campaigns/{campaign_id}")
def delete_campaign(
    campaign_id: str, sb: SupabaseUserClient = Depends(get_supabase_client)
) -> dict[str, str]:
    sb.delete("campaigns", {"id": f"eq.{campaign_id}"})
    return {"status": "deleted"}


@app.post("/api/campaigns/{campaign_id}/scopes")
def add_scope(
    campaign_id: str,
    body: ScopeCreateInput,
    sb: SupabaseUserClient = Depends(get_supabase_client),
) -> dict[str, Any]:
    rows = sb.insert(
        "scopes",
        {**body.model_dump(), "campaign_id": campaign_id, "user_id": sb.user.id},
        upsert=True,
        on_conflict="campaign_id,scope_code",
    )
    return {"scope": rows[0]}


@app.post("/api/campaigns/{campaign_id}/ads")
def add_ad(
    campaign_id: str,
    body: AdCreateInput,
    sb: SupabaseUserClient = Depends(get_supabase_client),
) -> dict[str, Any]:
    rows = sb.insert(
        "ads",
        {**body.model_dump(), "campaign_id": campaign_id, "user_id": sb.user.id},
        upsert=True,
        on_conflict="campaign_id,ad_code",
    )
    return {"ad": rows[0]}


@app.post("/api/campaigns/{campaign_id}/deliveries")
def add_delivery(
    campaign_id: str,
    body: DeliveryCreateInput,
    sb: SupabaseUserClient = Depends(get_supabase_client),
) -> dict[str, Any]:
    rows = sb.insert(
        "deliveries",
        {**body.model_dump(), "campaign_id": campaign_id, "user_id": sb.user.id},
        upsert=True,
        on_conflict="campaign_id,delivery_code",
    )
    return {"delivery": rows[0]}


@app.post("/api/campaigns/{campaign_id}/outcomes")
def add_outcome_report(
    campaign_id: str,
    body: OutcomeCreateInput,
    sb: SupabaseUserClient = Depends(get_supabase_client),
) -> dict[str, Any]:
    rows = sb.insert(
        "outcome_reports",
        {**body.model_dump(), "campaign_id": campaign_id, "user_id": sb.user.id},
        upsert=True,
        on_conflict="campaign_id,report_code",
    )
    return {"outcome_report": rows[0]}


@app.post("/api/campaigns/{campaign_id}/secondary")
def add_secondary_report(
    campaign_id: str,
    body: SecondaryCreateInput,
    sb: SupabaseUserClient = Depends(get_supabase_client),
) -> dict[str, Any]:
    rows = sb.insert(
        "secondary_reports",
        {**body.model_dump(), "campaign_id": campaign_id, "user_id": sb.user.id},
        upsert=True,
        on_conflict="campaign_id,report_code",
    )
    return {"secondary_report": rows[0]}


@app.post("/api/campaigns/{campaign_id}/limits")
def add_ad_limit(
    campaign_id: str,
    body: AdLimitCreateInput,
    sb: SupabaseUserClient = Depends(get_supabase_client),
) -> dict[str, Any]:
    rows = sb.insert(
        "ad_limits",
        {**body.model_dump(), "campaign_id": campaign_id, "user_id": sb.user.id},
        upsert=True,
        on_conflict="campaign_id,limit_code",
    )
    return {"ad_limit": rows[0]}


@app.post("/api/campaigns/{campaign_id}/import-csv")
async def import_campaign_csv(
    campaign_id: str,
    kind: str = Form(...),
    file: UploadFile = File(...),
    sb: SupabaseUserClient = Depends(get_supabase_client),
) -> dict[str, Any]:
    raw_bytes = await file.read()
    try:
        csv_text = raw_bytes.decode("utf-8-sig")
        table_name, on_conflict, rows = parse_uploaded_csv(
            kind=kind, csv_text=csv_text, campaign_id=campaign_id, user_id=sb.user.id
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    inserted = sb.insert(table_name, rows, upsert=True, on_conflict=on_conflict)
    return {"table": table_name, "imported_count": len(inserted)}


@app.post("/api/campaigns/{campaign_id}/ads/{ad_code}/media")
async def upload_ad_creative(
    campaign_id: str,
    ad_code: str,
    file: UploadFile = File(...),
    sb: SupabaseUserClient = Depends(get_supabase_client),
) -> dict[str, Any]:
    ads = sb.select("ads", {"campaign_id": f"eq.{campaign_id}", "ad_code": f"eq.{ad_code}"})
    if not ads:
        raise HTTPException(status_code=404, detail=f"Ad '{ad_code}' not found.")

    safe_name = (file.filename or "creative.jpg").replace(" ", "_")
    storage_path = f"{sb.user.id}/{campaign_id}/{ad_code}_{safe_name}"
    content = await file.read()
    sb.upload_media(storage_path, content, file.content_type or "application/octet-stream")

    existing_paths: list[str] = list(ads[0].get("media_paths") or [])
    if storage_path not in existing_paths:
        existing_paths.append(storage_path)
    updated = sb.update(
        "ads",
        {"id": f"eq.{ads[0]['id']}"},
        {"media_paths": existing_paths},
    )
    return {"ad": updated[0], "storage_path": storage_path}


@app.post("/api/decisions/run")
def run_decision(
    body: DecisionRunInput,
    x_gemini_api_key: Optional[str] = Header(default=None),
    sb: SupabaseUserClient = Depends(get_supabase_client),
) -> dict[str, Any]:
    case_id = f"run_{uuid.uuid4().hex[:8]}"
    req = MarketingRequest(
        case_id=case_id,
        campaign_id=body.campaign_id,
        question=body.question,
        as_of=body.as_of,
        decision_deadline=body.decision_deadline,
        budget_usd=body.budget_usd,
        objective=body.objective,
        success_event=body.success_event,
        outcome_value_usd=body.outcome_value_usd,
        incentive_cost_usd=body.incentive_cost_usd,
        secondary_metric=body.secondary_metric,
        secondary_operator=body.secondary_operator,
        secondary_limit_pct=body.secondary_limit_pct,
    )
    try:
        evidence = load_evidence_from_supabase(sb, body.campaign_id, req)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    def _media_loader(asset: MediaAsset) -> Optional[bytes]:
        if asset.storage_path:
            return sb.download_media(asset.storage_path)
        return None

    chosen_model = body.model_name or get_settings().gemini_model or DEFAULT_AGENT_MODEL
    result = run_saas_agent(
        evidence=evidence,
        media_bytes_loader=_media_loader,
        api_key_override=x_gemini_api_key,
        model_name=chosen_model,
    )
    eval_summary = evaluate_decision(evidence, result.plan, result.trace)

    saved_rows = sb.insert(
        "decision_runs",
        {
            "user_id": sb.user.id,
            "campaign_id": body.campaign_id,
            "request_payload": req.model_dump(),
            "plan_output": result.plan.model_dump(),
            "eval_summary": eval_summary,
            "trace_payload": result.trace.model_dump(),
        },
    )
    return {
        "decision_run": saved_rows[0],
        "plan": result.plan.model_dump(),
        "eval_summary": eval_summary,
        "trace": result.trace.model_dump(),
    }


@app.get("/api/decisions")
def list_decisions(
    campaign_id: Optional[str] = None,
    sb: SupabaseUserClient = Depends(get_supabase_client),
) -> dict[str, Any]:
    filters = {"campaign_id": f"eq.{campaign_id}"} if campaign_id else None
    return {"decisions": sb.select("decision_runs", filters=filters, order="created_at.desc")}


@app.get("/api/decisions/{run_id}")
def get_decision_detail(
    run_id: str,
    sb: SupabaseUserClient = Depends(get_supabase_client),
) -> dict[str, Any]:
    rows = sb.select("decision_runs", {"id": f"eq.{run_id}"})
    if not rows:
        raise HTTPException(status_code=404, detail="Decision run not found.")
    return {"decision_run": rows[0]}


@app.get("/api/decisions/{run_id}/export-csv", response_class=PlainTextResponse)
def export_decision_csv(
    run_id: str, sb: SupabaseUserClient = Depends(get_supabase_client)
) -> PlainTextResponse:
    rows = sb.select("decision_runs", {"id": f"eq.{run_id}"})
    if not rows:
        raise HTTPException(status_code=404, detail="Decision run not found.")
    plan = CampaignPlanOutput.model_validate(rows[0]["plan_output"])
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=OUTPUT_CSV_COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerow(plan.to_csv_row())
    return PlainTextResponse(
        content=buf.getvalue(),
        headers={"Content-Disposition": f'attachment; filename="decision_{plan.case_id}.csv"'},
    )
