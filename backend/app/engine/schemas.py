"""Strict Pydantic output schemas for AI Marketing Copilot plans and CSV export."""

from __future__ import annotations

import json
import math
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

MetricStatus = Literal["confirmed", "pending", "unavailable", "partial_window", "projected"]
SecondaryOperator = Literal["<=", ">=", "<", ">"]

OUTPUT_CSV_COLUMNS = [
    "case_id",
    "allocations_json",
    "unallocated_budget_usd",
    "decision_metrics_json",
    "creative_recommendations_json",
    "comparisons_json",
    "evidence_refs_json",
    "rationale",
]


def _compact_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ScopeRef(_StrictModel):
    scope_id: str = Field(..., min_length=1)


class AllocationItem(_StrictModel):
    ad_variant_id: str = Field(..., min_length=1)
    scope: ScopeRef
    allocation_usd: float = Field(..., ge=0.0)

    @field_validator("allocation_usd")
    @classmethod
    def _finite_allocation(cls, v: float) -> float:
        if not math.isfinite(v):
            raise ValueError("allocation_usd must be finite")
        return v


class PrimaryMetricResult(_StrictModel):
    name: str = Field(..., min_length=1)
    value: Optional[float] = None
    unit: str = Field(..., min_length=1)
    status: MetricStatus

    @model_validator(mode="after")
    def _check_value_consistency(self) -> "PrimaryMetricResult":
        if self.value is not None and not math.isfinite(self.value):
            raise ValueError("primary.value must be finite")
        if self.status in ("pending", "unavailable") and self.value is not None:
            raise ValueError(f"primary.value must be null when status is '{self.status}'")
        if self.status == "confirmed" and self.value is None:
            raise ValueError("primary.value must not be null when status is 'confirmed'")
        return self


class SecondaryMetricResult(_StrictModel):
    name: str = Field(..., min_length=1)
    value: Optional[float] = None
    unit: str = Field(..., min_length=1)
    status: MetricStatus
    operator: SecondaryOperator
    limit: float
    meets_limit: Optional[bool] = None
    numerator: Optional[int] = Field(default=None, ge=0)
    denominator: Optional[int] = Field(default=None, ge=0)

    @model_validator(mode="after")
    def _check_secondary_consistency(self) -> "SecondaryMetricResult":
        if self.value is not None and not math.isfinite(self.value):
            raise ValueError("secondary.value must be finite")
        if not math.isfinite(self.limit):
            raise ValueError("secondary.limit must be finite")
        if self.status in ("pending", "unavailable"):
            if self.value is not None or self.meets_limit is not None:
                raise ValueError(
                    f"secondary value and meets_limit must be null when status is '{self.status}'"
                )
        if self.status == "confirmed":
            if self.value is None or self.meets_limit is None:
                raise ValueError("secondary value and meets_limit required when confirmed")
        return self

    def to_json_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "name": self.name,
            "value": self.value,
            "unit": self.unit,
            "status": self.status,
            "operator": self.operator,
            "limit": self.limit,
            "meets_limit": self.meets_limit,
        }
        if self.numerator is not None:
            data["numerator"] = self.numerator
        if self.denominator is not None:
            data["denominator"] = self.denominator
        return data


class DecisionMetricItem(_StrictModel):
    ad_variant_id: str = Field(..., min_length=1)
    scope: ScopeRef
    spend_usd: Optional[float] = Field(default=None, ge=0.0)
    qualifying_outcomes: Optional[int] = Field(default=None, ge=0)
    primary: PrimaryMetricResult
    secondary: SecondaryMetricResult

    def to_json_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "ad_variant_id": self.ad_variant_id,
            "scope": self.scope.model_dump(),
        }
        if self.spend_usd is not None:
            data["spend_usd"] = self.spend_usd
        if self.qualifying_outcomes is not None:
            data["qualifying_outcomes"] = self.qualifying_outcomes
        data["primary"] = self.primary.model_dump()
        data["secondary"] = self.secondary.to_json_dict()
        return data


class CreativeRecommendationItem(_StrictModel):
    ad_variant_id: Optional[str] = None
    element: str = Field(..., min_length=1)
    proposed_change: str = Field(..., min_length=1)
    reference: Optional[str] = None
    reason: Optional[str] = None
    source_id: Optional[str] = None

    def to_json_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "ad_variant_id": self.ad_variant_id,
            "element": self.element,
            "proposed_change": self.proposed_change,
        }
        if self.reference is not None:
            data["reference"] = self.reference
        if self.reason is not None:
            data["reason"] = self.reason
        if self.source_id is not None:
            data["source_id"] = self.source_id
        return data


class ComparisonItem(_StrictModel):
    status: Literal["analyzed", "proposed"]
    comparison_id: Optional[str] = None
    arms: list[str] = Field(..., min_length=1)
    varied: list[str] = Field(..., min_length=1)
    held_fixed: list[str] = Field(..., min_length=1)
    finding: Optional[str] = None
    decision_rule: Optional[str] = None
    estimated_cost_usd: Optional[float] = Field(default=None, ge=0.0)
    available_for_test_usd: Optional[float] = Field(default=None, ge=0.0)
    fits_budget: Optional[bool] = None
    fits_deadline: Optional[bool] = None

    @model_validator(mode="after")
    def _check_comparison_fields(self) -> "ComparisonItem":
        if self.status == "analyzed":
            if not self.comparison_id or not self.finding:
                raise ValueError("comparison_id and finding required when status is 'analyzed'")
        else:
            if self.comparison_id is not None:
                self.comparison_id = None
            if not self.decision_rule and self.finding:
                self.decision_rule = self.finding
                self.finding = None
            if not self.decision_rule:
                raise ValueError("decision_rule required when status is 'proposed'")
        return self

    def to_json_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "status": self.status,
            "comparison_id": self.comparison_id,
            "arms": self.arms,
            "varied": self.varied,
            "held_fixed": self.held_fixed,
        }
        if self.finding is not None:
            data["finding"] = self.finding
        if self.decision_rule is not None:
            data["decision_rule"] = self.decision_rule
        if self.estimated_cost_usd is not None:
            data["estimated_cost_usd"] = self.estimated_cost_usd
        if self.available_for_test_usd is not None:
            data["available_for_test_usd"] = self.available_for_test_usd
        if self.fits_budget is not None:
            data["fits_budget"] = self.fits_budget
        if self.fits_deadline is not None:
            data["fits_deadline"] = self.fits_deadline
        return data


class EvidenceRefItem(_StrictModel):
    source_id: str = Field(..., min_length=1)
    detail: str = Field(..., min_length=1)


class CampaignPlanOutput(_StrictModel):
    case_id: str = Field(..., min_length=1)
    allocations_json: list[AllocationItem] = Field(default_factory=list)
    unallocated_budget_usd: float = Field(..., ge=0.0)
    decision_metrics_json: list[DecisionMetricItem] = Field(default_factory=list)
    creative_recommendations_json: list[CreativeRecommendationItem] = Field(
        default_factory=list
    )
    comparisons_json: list[ComparisonItem] = Field(default_factory=list)
    evidence_refs_json: list[EvidenceRefItem] = Field(default_factory=list)
    rationale: str = Field(..., min_length=1)

    def to_csv_row(self) -> dict[str, Any]:
        unalloc: float | int = (
            int(self.unallocated_budget_usd)
            if float(self.unallocated_budget_usd).is_integer()
            else round(self.unallocated_budget_usd, 2)
        )
        allocs = [
            {
                "ad_variant_id": a.ad_variant_id,
                "scope": a.scope.model_dump(),
                "allocation_usd": (
                    int(a.allocation_usd)
                    if float(a.allocation_usd).is_integer()
                    else round(a.allocation_usd, 2)
                ),
            }
            for a in self.allocations_json
        ]
        return {
            "case_id": self.case_id,
            "allocations_json": _compact_json(allocs),
            "unallocated_budget_usd": unalloc,
            "decision_metrics_json": _compact_json(
                [d.to_json_dict() for d in self.decision_metrics_json]
            ),
            "creative_recommendations_json": _compact_json(
                [c.to_json_dict() for c in self.creative_recommendations_json]
            ),
            "comparisons_json": _compact_json(
                [cmp.to_json_dict() for cmp in self.comparisons_json]
            ),
            "evidence_refs_json": _compact_json(
                [e.model_dump() for e in self.evidence_refs_json]
            ),
            "rationale": self.rationale,
        }
