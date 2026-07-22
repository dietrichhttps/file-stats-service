from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import select

from app.config import get_settings
from app.db import DownloadJob, SessionLocal, init_db
from app.routers import download, files

BASE_DIR = Path(__file__).resolve().parent

app = FastAPI(title="Сервис скачивания и анализа файлов")
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

app.include_router(download.router)
app.include_router(files.router)


@app.on_event("startup")
async def on_startup() -> None:
    settings = get_settings()
    settings.files_dir.mkdir(parents=True, exist_ok=True)
    await init_db()
    # Сбросить «зависший» running после рестарта процесса
    async with SessionLocal() as session:
        result = await session.execute(select(DownloadJob).where(DownloadJob.status == "running"))
        for job in result.scalars().all():
            job.status = "error"
            job.error_message = "Процесс был перезапущен во время скачивания"
        await session.commit()


@app.get("/", response_class=HTMLResponse)
async def index(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "index.html",
        {"candidate_id": get_settings().candidate_id},
    )


@app.get("/files", response_class=HTMLResponse)
async def files_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "files.html",
        {"page_size": get_settings().page_size},
    )
