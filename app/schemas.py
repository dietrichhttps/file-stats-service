from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class DownloadStatusResponse(BaseModel):
    status: str
    started_at_nsk: Optional[str] = None
    names_received: int = 0
    downloaded_count: int = 0
    message: str = ""
    error_message: Optional[str] = None


class FileItem(BaseModel):
    name: str
    downloaded_at: datetime
    downloaded_at_nsk: str


class FilesListResponse(BaseModel):
    items: List[FileItem]
    page: int
    page_size: int
    total: int
    total_pages: int


class StatsRequest(BaseModel):
    mode: Literal["ids", "page", "all"] = "ids"
    ids: List[str] = Field(default_factory=list)
    page: int = 1
    page_size: Optional[int] = None


class DigitCounts(BaseModel):
    counts: Dict[str, int]


class FileStats(BaseModel):
    name: str
    counts: Dict[str, int]


class StatsResponse(BaseModel):
    total: DigitCounts
    files: List[FileStats]
    selected_count: int
