"""신규 공고 카카오톡 알림."""
from __future__ import annotations

import logging
import os

from . import kakao
from .models import SOURCE_LABELS, Job
from .store import Store

log = logging.getLogger(__name__)

# 한 번 실행에서 개별 메시지로 보낼 최대 건수 (나머지는 요약 1건)
MAX_INDIVIDUAL = int(os.environ.get("KAKAO_MAX_MESSAGES", "10"))


def site_url() -> str:
    return os.environ.get("SITE_URL", "https://dldnjseh.github.io/kicpa-jobs/").rstrip("/") + "/"


def format_job(job: Job) -> str:
    src = ", ".join(dict.fromkeys(SOURCE_LABELS.get(l["source"], l["source"]) for l in job.links))
    lines = [f"[새 회계사 공고] {job.title}", f"· {job.company}"]
    if job.location:
        lines.append(f"· {job.location}")
    lines.append(f"· 마감 {job.deadline}" if job.deadline else "· 마감 원문 확인")
    lines.append(f"· 출처 {src}")
    return "\n".join(lines)


def notify_new(store: Store, dry_run: bool = False) -> int:
    """알림 안 보낸 공고를 전송하고 notified 표시. 보낸 메시지 수 반환."""
    pending = store.unnotified()
    if not store.seeded:
        # 첫 실행: 기존 공고 수백 건을 한꺼번에 보내지 않도록 '이미 본 것'으로 처리
        for j in pending:
            j.notified = True
        store.seeded = True
        log.info("첫 실행이라 기존 공고 %d건은 알림 없이 등록했습니다.", len(pending))
        return 0
    if not pending:
        return 0
    if dry_run:
        for j in pending:
            log.info("(알림 미전송) %s", format_job(j).replace("\n", " "))
        return 0
    if not kakao.is_configured():
        # 카카오 설정 전에 올라온 공고는 쌓아 두지 않고 '본 것'으로 처리 (설정 후 새 공고부터 알림)
        for j in pending:
            j.notified = True
        log.warning("카카오 설정이 없어 새 공고 %d건 알림을 건너뛰었습니다.", len(pending))
        return 0

    token = kakao.access_token()
    sent = 0
    for j in pending[:MAX_INDIVIDUAL]:
        kakao.send_text(token, format_job(j), f"{site_url()}#job-{j.id}")
        j.notified = True
        sent += 1
    rest = pending[MAX_INDIVIDUAL:]
    if rest:
        kakao.send_text(
            token,
            f"[새 회계사 공고] 외 {len(rest)}건이 더 올라왔습니다.\n" + "\n".join(f"· {j.company} {j.title}" for j in rest[:5]),
            site_url(),
            "전체 보기",
        )
        for j in rest:
            j.notified = True
        sent += 1
    return sent
