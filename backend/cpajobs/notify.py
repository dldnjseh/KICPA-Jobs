"""신규 공고 카카오톡 알림."""
from __future__ import annotations

import logging
import re
import os

from . import kakao
from .models import SOURCE_LABELS, Job
from .store import Store
from .text import today

log = logging.getLogger(__name__)

# 한 번 실행에서 개별 메시지로 보낼 최대 건수 (나머지는 요약 1건)
MAX_INDIVIDUAL = int(os.environ.get("KAKAO_MAX_MESSAGES", "10"))
# 하루 요약 알림을 보내는 시각 (KST, 시). 이 시각 이후 첫 수집 때 그날 하루치를 한 번에 보냄
DIGEST_HOUR = int(os.environ.get("DIGEST_HOUR", "17"))
TEXT_LIMIT = 200  # 카카오 텍스트 템플릿 최대 글자 수
WEEKDAYS = "월화수목금토일"


def site_url() -> str:
    return os.environ.get("SITE_URL", "https://dldnjseh.github.io/KICPA-Jobs/").rstrip("/") + "/"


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


def _digest_line(job: Job) -> str:
    title = re.sub(r"^\s*[\[<【(][^\]>】)]*[\]>】)]\s*", "", job.title) or job.title  # 머리말 [회사명] 제거
    line = f"· {job.company} | {title}"
    if job.deadline:
        line += f" (~{job.deadline[5:].replace('-', '/')})"
    return line if len(line) <= 70 else line[:69] + "…"


def build_digest(jobs: list[Job], day=None, max_messages: int | None = None) -> list[str]:
    """새 공고 목록을 카카오 텍스트(200자) 여러 개로 나눔."""
    day = day or today()
    max_messages = max_messages or MAX_INDIVIDUAL
    header = f"[회계사 채용공고] {day.month}/{day.day}({WEEKDAYS[day.weekday()]}) 새 공고 {len(jobs)}건"
    messages: list[str] = []
    cur = header
    for i, job in enumerate(jobs):
        line = _digest_line(job)
        if len(cur) + 1 + len(line) > TEXT_LIMIT:
            messages.append(cur)
            if len(messages) == max_messages - 1:
                # 마지막 메시지: 남은 건수 안내
                cur = f"(이어서) 외 {len(jobs) - i}건은 사이트에서 확인하세요."
                break
            cur = f"(이어서 {len(messages) + 1})"
        cur += "\n" + line
    messages.append(cur)
    return messages


def digest_due(store: Store, now_kst_hour: int | None = None) -> bool:
    """오늘 요약 알림을 보낼 때가 됐는지 (DIGEST_HOUR 이후 & 오늘 아직 안 보냄)."""
    import datetime as dt

    hour = now_kst_hour if now_kst_hour is not None else dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).hour
    return hour >= DIGEST_HOUR and store.last_digest != today().isoformat()


def notify_digest(store: Store, force: bool = False) -> int:
    """쌓인 새 공고를 하루 한 번 목록으로 전송. 보낸 메시지 수 반환."""
    if not store.seeded or not kakao.is_configured():
        return notify_new(store)  # 첫 실행·미설정 처리는 기존 로직과 동일 (전송 없이 정리)
    if not force and not digest_due(store):
        return 0
    pending = store.unnotified()
    store.last_digest = today().isoformat()
    if not pending:
        log.info("오늘 새 공고가 없어 요약 알림을 보내지 않았습니다.")
        return 0
    token = kakao.access_token()
    messages = build_digest(pending)
    for text in messages:
        kakao.send_text(token, text, f"{site_url()}#new", "전체 보기")
    for j in pending:
        j.notified = True
    return len(messages)
