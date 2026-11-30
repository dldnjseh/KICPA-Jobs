"""서버 모드: FastAPI 로 API + 웹사이트를 제공하고, 주기적으로 수집·알림을 실행합니다.

실행: python -m cpajobs serve  (기본 포트 8000, 30분마다 수집)
GitHub Pages 모드에서는 이 서버 없이 같은 형식의 api/jobs.json 이 정적 파일로 배포됩니다.
"""
from __future__ import annotations

import asyncio
import logging
import os
from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .export import public_payload
from .pipeline import run_once
from .store import Store

log = logging.getLogger(__name__)
WEB_DIR = Path(__file__).resolve().parents[2] / "web"
INTERVAL_MIN = int(os.environ.get("COLLECT_INTERVAL_MIN", "30"))

app = FastAPI(title="회계사 채용공고 API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"])
_lock = asyncio.Lock()


@app.get("/api/jobs.json")
def jobs_json():
    """웹·앱 공용 엔드포인트 (GitHub Pages 의 api/jobs.json 과 같은 형식)."""
    return public_payload(Store())


@app.get("/api/jobs")
def jobs(q: str | None = Query(None, description="제목·회사명 검색"), source: str | None = None):
    payload = public_payload(Store())
    items = payload["jobs"]
    if q:
        ql = q.lower()
        items = [j for j in items if ql in j["title"].lower() or ql in j["company"].lower()]
    if source:
        items = [j for j in items if any(l["source"] == source for l in j["links"])]
    return {**payload, "count": len(items), "jobs": items}


@app.get("/api/health")
def health():
    s = Store()
    return {"ok": True, "updated_at": s.updated_at, "count": len(s.jobs)}


async def _loop():
    while True:
        async with _lock:
            try:
                await asyncio.to_thread(run_once, None, True)
            except Exception:
                log.exception("주기 수집 실패")
        await asyncio.sleep(INTERVAL_MIN * 60)


@app.on_event("startup")
async def _start():
    if INTERVAL_MIN > 0:
        asyncio.create_task(_loop())


if WEB_DIR.exists():
    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
