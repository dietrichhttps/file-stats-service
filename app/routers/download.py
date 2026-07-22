from fastapi import APIRouter, HTTPException

from app.schemas import DownloadStatusResponse
from app.services import downloader as downloader_service

router = APIRouter(prefix="/api/download", tags=["download"])


@router.post("/start", response_model=DownloadStatusResponse)
async def start_download() -> DownloadStatusResponse:
    result = await downloader_service.start_download()
    if not result.get("started") and result.get("reason") == "already_running":
        raise HTTPException(status_code=409, detail="Скачивание уже выполняется")
    return DownloadStatusResponse(**{k: v for k, v in result.items() if k in DownloadStatusResponse.model_fields})


@router.get("/status", response_model=DownloadStatusResponse)
async def download_status() -> DownloadStatusResponse:
    data = await downloader_service.get_job_status()
    return DownloadStatusResponse(**data)
