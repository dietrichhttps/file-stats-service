# Сервис скачивания и анализа файлов

Веб-сервис с UI: скачивает каталог текстовых файлов через внешнее API, сохраняет их локально и считает частоту цифр 0–9.

## Стек

- **Python 3.12** (локально достаточно 3.9+)
- **FastAPI** + **Uvicorn** — HTTP API и веб-сервер
- **Jinja2** + vanilla JS / CSS — простой UI
- **httpx** — асинхронный клиент внешнего API
- **SQLAlchemy 2** + **aiosqlite** / **SQLite** — метаданные файлов и статус скачивания
- **Pydantic Settings** — конфигурация из env
- **Docker** / **Docker Compose** — запуск и деплой

## Быстрый старт (Docker)

Нужны Docker и Docker Compose.

```bash
cd file-stats-service
cp .env.example .env
# при желании отредактируйте CANDIDATE_ID в .env

docker compose up --build
```

Откройте http://127.0.0.1:8000/

Данные (SQLite и скачанные файлы) сохраняются в `./data` через volume.

Остановка:

```bash
docker compose down
```

## Переменные окружения

| Переменная | Описание | По умолчанию |
|---|---|---|
| `CANDIDATE_ID` | Идентификатор кандидата на внешнем API | `candidate-local-001` |
| `EXTERNAL_API_BASE` | Базовый URL внешнего API | `http://91.199.149.128:18001` |
| `REQUEST_PAUSE_SECONDS` | Пауза между запросами к внешнему API | `1.5` |

При `429` клиент ждёт `Retry-After` и продолжает. При `403` (бан ~30 мин) задача переходит в `error` — перезапустите скачивание после разблокировки.

## Локальный запуск без Docker

- Python 3.9+

```bash
cd file-stats-service
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

## Возможности

1. **Скачивание** — кнопка «Скачать данные» запускает цикл `names → download (≤3) → downloaded` до пустого списка имён. Учитывается `Retry-After` при `429`/`403`.
2. **Прогресс** — время старта по Новосибирску (НСК) и счётчики «получено N / скачано M из N».
3. **Файлы** — список с сортировкой по времени, пагинация, выбор (точечно / страница / все).
4. **Расчёты** — общая и пофайловая статистика цифр.

## API своего сервиса

- `POST /api/download/start`
- `GET /api/download/status`
- `GET /api/files?page=&page_size=`
- `POST /api/files/stats` — `{ "mode": "ids"|"page"|"all", "ids": [...], "page": 1 }`
