from __future__ import annotations

import asyncio
import logging
from typing import Any, Awaitable, Callable, Dict, List, Optional

import httpx

from app.config import Settings

logger = logging.getLogger(__name__)

WaitCallback = Callable[[int, float, str], Awaitable[None]]


class ExternalApiError(Exception):
    def __init__(self, message: str, status_code: Optional[int] = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class ExternalFilesClient:
    def __init__(
        self,
        settings: Settings,
        on_wait: Optional[WaitCallback] = None,
    ) -> None:
        self._base = settings.external_api_base.rstrip("/")
        self._candidate_id = settings.candidate_id
        self._pause = settings.request_pause_seconds
        self._on_wait = on_wait
        self._client = httpx.AsyncClient(timeout=60.0)

    async def aclose(self) -> None:
        await self._client.aclose()

    def _headers(self) -> Dict[str, str]:
        return {"X-Candidate-Id": self._candidate_id}

    async def _request(
        self,
        method: str,
        path: str,
        *,
        json: Optional[Dict[str, Any]] = None,
        expect_json: bool = True,
    ) -> Any:
        url = f"{self._base}{path}"
        while True:
            if self._pause > 0:
                await asyncio.sleep(self._pause)

            response = await self._client.request(
                method,
                url,
                headers=self._headers(),
                json=json,
            )

            if response.status_code == 429:
                retry_after = response.headers.get("Retry-After", "5")
                try:
                    delay = max(float(retry_after), 2.0)
                except ValueError:
                    delay = 5.0
                detail = ""
                try:
                    detail = response.json().get("detail", "")
                except Exception:
                    detail = response.text
                logger.warning("Rate limited (429): waiting %ss. %s", delay, detail)
                if self._on_wait:
                    await self._on_wait(429, delay, detail or "Слишком много запросов")
                await asyncio.sleep(delay)
                continue

            if response.status_code == 403:
                detail = ""
                try:
                    detail = response.json().get("detail", "")
                except Exception:
                    detail = response.text
                retry_after = response.headers.get("Retry-After", "")
                message = detail or "Доступ временно заблокирован"
                if retry_after:
                    message = f"{message} (Retry-After: {retry_after}с)"
                raise ExternalApiError(message, status_code=403)

            if response.status_code >= 400:
                detail = response.text
                try:
                    detail = response.json().get("detail", detail)
                except Exception:
                    pass
                raise ExternalApiError(
                    f"{method} {path} failed: {detail}",
                    status_code=response.status_code,
                )

            if expect_json:
                return response.json()
            return response.content

    async def get_file_names(self) -> List[str]:
        data = await self._request("GET", "/api/files/names")
        return list(data.get("file_names") or [])

    async def download_files(self, file_names: List[str]) -> bytes:
        return await self._request(
            "POST",
            "/api/files/download",
            json={"file_names": file_names},
            expect_json=False,
        )

    async def mark_downloaded(self, file_names: List[str]) -> Dict[str, int]:
        return await self._request(
            "POST",
            "/api/files/downloaded",
            json={"file_names": file_names},
        )
