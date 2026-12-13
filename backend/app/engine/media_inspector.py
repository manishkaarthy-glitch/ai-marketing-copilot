"""Selective multimodal creative inspection supporting cloud storage bytes."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any, Callable, Optional

from google.genai import types
from pydantic import BaseModel, Field

from app.engine.models import AdRecord, MediaAsset

DEFAULT_MEDIA_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")

_CREATIVE_TRIGGER_RE = re.compile(
    r"\b(?:video|opening|opener|timestamp|scene|shot|frame|image|still|photo|visual|creative|peer|new\s+creative|thumbnail|cup|phone|demo|shown|carousel|film)\b",
    re.IGNORECASE,
)

_MIME_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".mp4": "video/mp4",
    ".mov": "video/quicktime",
    ".webm": "video/webm",
}

MediaBytesLoader = Callable[[MediaAsset], Optional[bytes]]


class MediaInspectionResult(BaseModel):
    ad_id: str
    inspected_files: list[str] = Field(default_factory=list)
    observed_elements: list[str] = Field(default_factory=list)
    timestamps_or_details: list[str] = Field(default_factory=list)
    strategic_hypotheses: list[str] = Field(default_factory=list)
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0
    error: Optional[str] = None


def should_inspect_media(question: str, ad: AdRecord) -> bool:
    existing = [m for m in ad.media_files if m.exists]
    return bool(existing and _CREATIVE_TRIGGER_RE.search(question))


def sanitize_secret(message: str, secret: Optional[str]) -> str:
    if secret:
        return message.replace(secret, "[REDACTED]")
    return message


def _extract_json_block(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return json.loads(cleaned)


def inspect_ad_media(
    ad: AdRecord,
    focus_question: str,
    client: Any,
    media_bytes_loader: Optional[MediaBytesLoader] = None,
    model_name: str = DEFAULT_MEDIA_MODEL,
    api_key_for_redaction: Optional[str] = None,
    max_assets: int = 4,
) -> MediaInspectionResult:
    existing_assets = [m for m in ad.media_files if m.exists]
    if not existing_assets or media_bytes_loader is None:
        return MediaInspectionResult(
            ad_id=ad.ad_id,
            model=model_name,
            error=f"No loadable media files available for {ad.ad_id}.",
        )

    parts: list[Any] = []
    inspected_paths: list[str] = []
    for asset in existing_assets[:max_assets]:
        raw_bytes = media_bytes_loader(asset)
        if not raw_bytes:
            continue
        ext = Path(asset.relative_path).suffix.lower()
        mime = _MIME_TYPES.get(ext, "application/octet-stream")
        parts.append(types.Part.from_bytes(data=raw_bytes, mime_type=mime))
        inspected_paths.append(asset.relative_path)

    if not parts:
        return MediaInspectionResult(
            ad_id=ad.ad_id,
            model=model_name,
            error=f"Could not load media bytes for {ad.ad_id}.",
        )

    prompt = (
        f"Inspect the attached media for ad '{ad.ad_id}' (brand: {ad.brand}, source: {ad.ad_source}).\n"
        f"Ad copy: {ad.ad_copy or '[none]'}\n"
        f"CTA: {ad.cta or '[none]'}\n"
        f"Question to answer: {focus_question}\n\n"
        "Return ONLY valid JSON with keys: "
        '{"observed_elements": [str], "timestamps_or_details": [str], "strategic_hypotheses": [str]}'
    )
    parts.append(prompt)

    try:
        response = client.models.generate_content(
            model=model_name,
            contents=parts,
            config=types.GenerateContentConfig(temperature=0.0),
        )
        usage = getattr(response, "usage_metadata", None)
        in_tok = int(getattr(usage, "prompt_token_count", 0) or 0)
        out_tok = int(getattr(usage, "candidates_token_count", 0) or 0)
        tot_tok = int(getattr(usage, "total_token_count", 0) or (in_tok + out_tok))
        parsed = _extract_json_block(response.text or "{}")
        return MediaInspectionResult(
            ad_id=ad.ad_id,
            inspected_files=inspected_paths,
            observed_elements=[str(x) for x in parsed.get("observed_elements", [])],
            timestamps_or_details=[str(x) for x in parsed.get("timestamps_or_details", [])],
            strategic_hypotheses=[str(x) for x in parsed.get("strategic_hypotheses", [])],
            model=model_name,
            input_tokens=in_tok,
            output_tokens=out_tok,
            total_tokens=tot_tok,
        )
    except Exception as exc:
        return MediaInspectionResult(
            ad_id=ad.ad_id,
            inspected_files=inspected_paths,
            model=model_name,
            error=sanitize_secret(str(exc), api_key_for_redaction),
        )
