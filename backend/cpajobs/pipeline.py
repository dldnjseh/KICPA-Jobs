"""한 번 실행: 수집 → 저장 → (API 파일 생성) → 카카오 알림."""
from __future__ import annotations

import logging
from pathlib import Path

from .collect import run_collect
from .export import write_api
from .notify import notify_digest, notify_new
from .store import Store

log = logging.getLogger(__name__)


NOTIFY_MODES = ("daily", "instant", "off")


def run_once(
    out_dir: Path | str | None = None,
    notify: bool = True,
    only: list[str] | None = None,
    mode: str = "daily",
) -> dict:
    """mode: daily = 매일 DIGEST_HOUR(기본 17시) 이후 첫 실행에 하루치 목록 전송 (나머지 실행은 쌓아 둠)
             instant = 새 공고가 보이면 바로 전송,  off = 전송 없이 '본 것'으로 처리"""
    store = Store()
    result = run_collect(store, only=only)
    sent = 0
    if notify and mode != "off":
        try:
            sent = notify_digest(store) if mode == "daily" else notify_new(store)
        except Exception:
            # 알림이 실패해도 수집 결과는 저장 (다음 실행에 다시 시도)
            log.exception("카카오 알림 실패")
    else:
        # 알림 끈 실행에서 본 공고는 '이미 본 것'으로 처리 (나중에 몰아서 보내지 않도록)
        for j in store.unnotified():
            j.notified = True
        store.seeded = True
    store.save()
    if out_dir:
        write_api(store, out_dir)
    summary = {
        "total": len(store.jobs),
        "new": len(result.new_jobs),
        "per_source": result.counts,
        "errors": result.errors,
        "pruned": result.pruned,
        "kakao_messages": sent,
    }
    log.info("완료: %s", summary)
    return summary
