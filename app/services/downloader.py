from __future__ import annotations

import asyncio
import io
import logging
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.db import DownloadJob, FileRecord, SessionLocal
from app.services.external_api import ExternalApiError, ExternalFilesClient

logger = logging.getLogger(__name__)
NSK = ZoneInfo("Asia/Novosibirsk")

_lock = asyncio.Lock()
_task: Optional[asyncio.Task] = None


def format_nsk(dt: Optional[datetime]) -> Optional[str]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(NSK).strftime("%Y-%m-%d %H:%M:%S %Z")


def status_message(job: DownloadJob) -> str:
    n = job.names_received
    m = job.downloaded_count
    if job.status == "idle":
        return "Скачивание ещё не запускалось."
    if job.status == "running":
        base = f"получено {n} названий файлов, скачиваю / скачано {m} из {n}"
        if job.error_message:
            return f"{base}. {job.error_message}"
        return base
    if job.status == "done":
        return f"получено {n} названий файлов, скачано {m} из {n}"
    if job.status == "error":
        return f"ошибка после {m} из {n}: {job.error_message or 'неизвестно'}"
    return ""


async def get_or_create_job(session: AsyncSession) -> DownloadJob:
    result = await session.execute(select(DownloadJob).order_by(DownloadJob.id).limit(1))
    job = result.scalar_one_or_none()
    if job is None:
        job = DownloadJob(status="idle", names_received=0, downloaded_count=0)
        session.add(job)
        await session.commit()
        await session.refresh(job)
    return job


async def get_job_status() -> Dict:
    async with SessionLocal() as session:
        job = await get_or_create_job(session)
        return {
            "status": job.status,
            "started_at_nsk": format_nsk(job.started_at),
            "names_received": job.names_received,
            "downloaded_count": job.downloaded_count,
            "message": status_message(job),
            "error_message": job.error_message,
        }


async def _update_job(session: AsyncSession, job_id: int, **fields) -> DownloadJob:
    job = await session.get(DownloadJob, job_id)
    assert job is not None
    for key, value in fields.items():
        setattr(job, key, value)
    await session.commit()
    await session.refresh(job)
    return job


def _chunked(items: List[str], size: int = 3) -> List[List[str]]:
    return [items[i : i + size] for i in range(0, len(items), size)]


async def _save_zip_files(
    session: AsyncSession,
    zip_bytes: bytes,
    files_dir: Path,
) -> List[str]:
    saved: List[str] = []
    now = datetime.now(timezone.utc)
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            name = Path(info.filename).name
            if not name:
                continue
            target = files_dir / name
            with zf.open(info) as src, open(target, "wb") as dst:
                dst.write(src.read())

            existing = await session.get(FileRecord, name)
            if existing is None:
                session.add(
                    FileRecord(
                        name=name,
                        downloaded_at=now,
                        path=str(target),
                    )
                )
            else:
                existing.downloaded_at = now
                existing.path = str(target)
            saved.append(name)
    await session.commit()
    return saved


async def run_download_loop(job_id: int, settings: Settings) -> None:
    async def on_wait(_code: int, delay: float, detail: str) -> None:
        async with SessionLocal() as session:
            await _update_job(
                session,
                job_id,
                error_message=f"Пауза {int(delay)}с из‑за лимита запросов. {detail}",
            )

    client = ExternalFilesClient(settings, on_wait=on_wait)
    try:
        while True:
            names = await client.get_file_names()
            if not names:
                async with SessionLocal() as session:
                    await _update_job(session, job_id, status="done", error_message=None)
                logger.info("Download complete for job %s", job_id)
                return

            async with SessionLocal() as session:
                job = await session.get(DownloadJob, job_id)
                assert job is not None
                await _update_job(
                    session,
                    job_id,
                    names_received=job.names_received + len(names),
                    error_message=None,
                )

            for chunk in _chunked(names, 3):
                zip_bytes = await client.download_files(chunk)
                async with SessionLocal() as session:
                    await _save_zip_files(session, zip_bytes, settings.files_dir)
                    job = await session.get(DownloadJob, job_id)
                    assert job is not None
                    await _update_job(
                        session,
                        job_id,
                        downloaded_count=job.downloaded_count + len(chunk),
                        error_message=None,
                    )
                await client.mark_downloaded(chunk)
    except asyncio.CancelledError:
        async with SessionLocal() as session:
            await _update_job(
                session,
                job_id,
                status="error",
                error_message="Скачивание отменено",
            )
        raise
    except ExternalApiError as exc:
        logger.exception("External API error")
        async with SessionLocal() as session:
            await _update_job(session, job_id, status="error", error_message=str(exc))
    except Exception as exc:
        logger.exception("Unexpected download error")
        async with SessionLocal() as session:
            await _update_job(session, job_id, status="error", error_message=str(exc))
    finally:
        await client.aclose()


async def start_download() -> Dict:
    global _task

    async with _lock:
        if _task is not None and not _task.done():
            return {
                "started": False,
                "reason": "already_running",
                **(await get_job_status()),
            }

        async with SessionLocal() as session:
            job = await get_or_create_job(session)
            job = await _update_job(
                session,
                job.id,
                status="running",
                started_at=datetime.now(timezone.utc),
                names_received=0,
                downloaded_count=0,
                error_message=None,
            )
            job_id = job.id

        settings = get_settings()
        _task = asyncio.create_task(run_download_loop(job_id, settings))
        return {"started": True, **(await get_job_status())}
