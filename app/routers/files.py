from __future__ import annotations

from math import ceil
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import FileRecord, get_session
from app.schemas import (
    DigitCounts,
    FileItem,
    FileStats,
    FilesListResponse,
    StatsRequest,
    StatsResponse,
)
from app.services.downloader import format_nsk
from app.services.stats import count_digits_in_file, empty_counts, merge_counts

router = APIRouter(prefix="/api/files", tags=["files"])


@router.get("", response_model=FilesListResponse)
async def list_files(
    page: int = Query(1, ge=1),
    page_size: Optional[int] = Query(None, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
) -> FilesListResponse:
    settings = get_settings()
    size = page_size or settings.page_size

    total = await session.scalar(select(func.count()).select_from(FileRecord)) or 0
    total_pages = max(1, ceil(total / size)) if total else 1
    page = min(page, total_pages)

    result = await session.execute(
        select(FileRecord)
        .order_by(FileRecord.downloaded_at.desc(), FileRecord.name.asc())
        .offset((page - 1) * size)
        .limit(size)
    )
    rows = result.scalars().all()
    items = [
        FileItem(
            name=row.name,
            downloaded_at=row.downloaded_at,
            downloaded_at_nsk=format_nsk(row.downloaded_at) or "",
        )
        for row in rows
    ]
    return FilesListResponse(
        items=items,
        page=page,
        page_size=size,
        total=total,
        total_pages=total_pages,
    )


async def _resolve_file_names(
    session: AsyncSession,
    body: StatsRequest,
) -> List[FileRecord]:
    settings = get_settings()
    size = body.page_size or settings.page_size

    if body.mode == "all":
        result = await session.execute(
            select(FileRecord).order_by(FileRecord.downloaded_at.desc(), FileRecord.name.asc())
        )
        return list(result.scalars().all())

    if body.mode == "page":
        result = await session.execute(
            select(FileRecord)
            .order_by(FileRecord.downloaded_at.desc(), FileRecord.name.asc())
            .offset((body.page - 1) * size)
            .limit(size)
        )
        return list(result.scalars().all())

    if not body.ids:
        raise HTTPException(status_code=400, detail="Не выбраны файлы")

    result = await session.execute(
        select(FileRecord).where(FileRecord.name.in_(body.ids))
    )
    rows = list(result.scalars().all())
    if not rows:
        raise HTTPException(status_code=404, detail="Файлы не найдены")
    # preserve selection order where possible
    by_name = {r.name: r for r in rows}
    ordered = [by_name[n] for n in body.ids if n in by_name]
    return ordered


@router.post("/stats", response_model=StatsResponse)
async def compute_stats(
    body: StatsRequest,
    session: AsyncSession = Depends(get_session),
) -> StatsResponse:
    records = await _resolve_file_names(session, body)
    total = empty_counts()
    per_file: List[FileStats] = []

    for record in records:
        path = Path(record.path)
        if not path.exists():
            raise HTTPException(
                status_code=404,
                detail=f"Файл отсутствует на диске: {record.name}",
            )
        counts = count_digits_in_file(path)
        per_file.append(FileStats(name=record.name, counts=counts))
        total = merge_counts(total, counts)

    return StatsResponse(
        total=DigitCounts(counts=total),
        files=per_file,
        selected_count=len(records),
    )
