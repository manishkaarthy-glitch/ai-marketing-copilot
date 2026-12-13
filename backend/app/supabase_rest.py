"""User-scoped Supabase Auth, PostgREST, and Storage client over httpx (RLS-enforced)."""

from __future__ import annotations

from typing import Any, Optional

import httpx
from fastapi import Depends, Header, HTTPException, status
from pydantic import BaseModel

from app.config import Settings, get_settings


class CurrentUser(BaseModel):
    id: str
    email: Optional[str] = None
    access_token: str


class SupabaseUserClient:
    """Executes PostgREST and Storage requests as the authenticated Supabase user."""

    def __init__(self, settings: Settings, user: CurrentUser) -> None:
        self.base_url = settings.supabase_url
        self.anon_key = settings.supabase_anon_key
        self.user = user
        self._headers = {
            "apikey": self.anon_key,
            "Authorization": f"Bearer {self.user.access_token}",
        }

    def select(
        self, table: str, filters: Optional[dict[str, str]] = None, order: Optional[str] = None
    ) -> list[dict[str, Any]]:
        params: dict[str, str] = {"select": "*"}
        if filters:
            params.update(filters)
        if order:
            params["order"] = order
        resp = httpx.get(
            f"{self.base_url}/rest/v1/{table}",
            headers=self._headers,
            params=params,
            timeout=20.0,
        )
        if resp.status_code >= 400:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Supabase select on '{table}' failed: {resp.text}",
            )
        return resp.json()

    _NOT_NULL_COLUMN_DEFAULTS: dict[str, Any] = {
        "brief_markdown": "",
        "is_demo": False,
        "is_peer": False,
        "ad_source": "campaign",
        "media_paths": [],
        "reason": "",
        "impressions": 0,
        "clicks": 0,
        "spend_usd": 0.0,
        "stage": "outcome",
        "window_days": 7,
        "assignment_method": "Randomized split",
    }

    def insert(
        self,
        table: str,
        payload: dict[str, Any] | list[dict[str, Any]],
        upsert: bool = False,
        on_conflict: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        if isinstance(payload, list) and len(payload) > 1:
            all_keys = sorted({k for row in payload for k in row.keys()})
            payload = [
                {
                    k: (
                        row[k]
                        if k in row
                        else self._NOT_NULL_COLUMN_DEFAULTS.get(k, None)
                    )
                    for k in all_keys
                }
                for row in payload
            ]
        prefer = "return=representation"
        if upsert:
            prefer = "resolution=merge-duplicates,return=representation"
        headers = {**self._headers, "Content-Type": "application/json", "Prefer": prefer}
        params = {"on_conflict": on_conflict} if (upsert and on_conflict) else None
        resp = httpx.post(
            f"{self.base_url}/rest/v1/{table}",
            headers=headers,
            params=params,
            json=payload,
            timeout=25.0,
        )
        if resp.status_code >= 400:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Supabase insert into '{table}' failed: {resp.text}",
            )
        return resp.json()

    def update(
        self, table: str, filters: dict[str, str], payload: dict[str, Any]
    ) -> list[dict[str, Any]]:
        headers = {
            **self._headers,
            "Content-Type": "application/json",
            "Prefer": "return=representation",
        }
        resp = httpx.patch(
            f"{self.base_url}/rest/v1/{table}",
            headers=headers,
            params=filters,
            json=payload,
            timeout=20.0,
        )
        if resp.status_code >= 400:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Supabase update on '{table}' failed: {resp.text}",
            )
        return resp.json()

    def delete(self, table: str, filters: dict[str, str]) -> None:
        resp = httpx.delete(
            f"{self.base_url}/rest/v1/{table}",
            headers=self._headers,
            params=filters,
            timeout=20.0,
        )
        if resp.status_code >= 400:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Supabase delete on '{table}' failed: {resp.text}",
            )

    def upload_media(
        self, storage_path: str, file_bytes: bytes, content_type: str
    ) -> str:
        headers = {
            **self._headers,
            "Content-Type": content_type,
            "x-upsert": "true",
        }
        resp = httpx.post(
            f"{self.base_url}/storage/v1/object/ad-media/{storage_path}",
            headers=headers,
            content=file_bytes,
            timeout=60.0,
        )
        if resp.status_code >= 400:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Storage upload failed: {resp.text}",
            )
        return storage_path

    def download_media(self, storage_path: str) -> Optional[bytes]:
        resp = httpx.get(
            f"{self.base_url}/storage/v1/object/authenticated/ad-media/{storage_path}",
            headers=self._headers,
            timeout=60.0,
        )
        if resp.status_code == 200:
            return resp.content
        return None


def get_current_user(
    authorization: Optional[str] = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> CurrentUser:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Bearer access token.",
        )
    token = authorization.split(" ", 1)[1].strip()
    if not settings.supabase_url or not settings.supabase_anon_key:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Backend SUPABASE_URL or SUPABASE_ANON_KEY is not configured.",
        )
    resp = httpx.get(
        f"{settings.supabase_url}/auth/v1/user",
        headers={"apikey": settings.supabase_anon_key, "Authorization": f"Bearer {token}"},
        timeout=15.0,
    )
    if resp.status_code != 200:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired Supabase session token.",
        )
    data = resp.json()
    return CurrentUser(id=data["id"], email=data.get("email"), access_token=token)


def get_supabase_client(
    user: CurrentUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> SupabaseUserClient:
    return SupabaseUserClient(settings=settings, user=user)
