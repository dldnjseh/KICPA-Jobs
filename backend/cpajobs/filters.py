"""노출·알림 조건 (웹사이트, 앱, 카카오톡 공통).

환경변수로 바꿀 수 있습니다.
- EXCLUDE_SOURCES   : 제외할 출처 (기본 kicpa_trainee = 한공회 구인(수습CPA))
- MIN_CAREER_YEARS  : 최소 요구 경력이 이 값 미만인 공고 제외 (기본 5, 0 이면 끔)
- EXCLUDE_PARTNER   : 1(기본)이면 제목에 파트너·개업·독립채산 등이 들어간 영입 공고 제외
- KICPA_MAX_AGE_DAYS: 한공회 공고는 등록일로부터 이 일수(기본 7)가 지나면 제외 (0 이면 끔)

경력 판단: 경력 칸과 제목에서 '최소 요구 연차'를 읽습니다.
  '경력5년↑', '5~10년', '5년 이상'  → 5년 (통과)
  '3~5년', '경력 2~5년', '3~4년차'   → 3, 2, 3년 (제외)
  '신입'                              → 0년 (제외)
  '무관'·'경력무관'이고 제목에도 연차가 없으면 판단할 수 없어 그대로 둡니다
  (한공회의 파트너·개업 회계사 공고 대부분이 경력 '무관'으로 올라오기 때문).
"""
from __future__ import annotations

import os
import re
from datetime import date, datetime, timedelta, timezone

from .models import Job

EXCLUDE_SOURCES = {s.strip() for s in os.environ.get("EXCLUDE_SOURCES", "kicpa_trainee").split(",") if s.strip()}
MIN_CAREER_YEARS = int(os.environ.get("MIN_CAREER_YEARS", "5"))

_TRAINEE = re.compile(r"수습")
# 개업·파트너 회계사 모집 (고용이 아닌 영입·독립채산 형태)
_PARTNER = re.compile(r"파트너|개업|독립\s*채산|지점\s*[·.,/]?\s*분실|분실\s*개설|지점\s*개설|팀\s*단위", re.IGNORECASE)
EXCLUDE_PARTNER = os.environ.get("EXCLUDE_PARTNER", "1") != "0"
KICPA_MAX_AGE_DAYS = int(os.environ.get("KICPA_MAX_AGE_DAYS", "7"))
_KST = timezone(timedelta(hours=9))


def today_kst() -> date:
    return datetime.now(_KST).date()


def kicpa_too_old(job: Job, today: date | None = None) -> bool:
    """한공회 공고이고 등록일로부터 만 KICPA_MAX_AGE_DAYS 일이 지났으면 True."""
    if KICPA_MAX_AGE_DAYS <= 0 or not job.posted_at:
        return False
    if not any(l["source"].startswith("kicpa") for l in job.links):
        return False
    try:
        posted = date.fromisoformat(job.posted_at)
    except ValueError:
        return False
    return ((today or today_kst()) - posted).days >= KICPA_MAX_AGE_DAYS
_RANGE = re.compile(r"(?<!\d)(\d{1,2})\s*(?:년)?\s*[~\-]\s*\d{1,2}\s*년")  # 3~5년, 3년~5년
_ATLEAST = re.compile(r"(?<!\d)(\d{1,2})\s*년\s*(?:↑|이상|\+)")  # 5년↑, 5년 이상
_YEARS = re.compile(r"(?:경력\s*)(?<!\d)(\d{1,2})\s*년")  # 경력 7년
_NTH = re.compile(r"(?<!\d)(\d{1,2})\s*(?:~\s*\d{1,2}\s*)?년차")  # 3~4년차, 5년차
_NONE = re.compile(r"신입|경력\s*없")


def min_career_years(text: str) -> int | None:
    """문자열에서 최소 요구 경력(년). 알 수 없으면 None."""
    found = [int(m.group(1)) for rx in (_RANGE, _ATLEAST, _YEARS, _NTH) for m in rx.finditer(text)]
    if found:
        return min(found)
    if _NONE.search(text):
        return 0
    return None


def job_min_years(job: Job) -> int | None:
    # 경력 칸이 우선, 없으면 제목에서
    for text in (job.career, job.title):
        if text:
            y = min_career_years(text)
            if y is not None:
                return y
    return None


def passes(job: Job) -> bool:
    sources = {l["source"] for l in job.links}
    if sources and sources <= EXCLUDE_SOURCES:
        return False
    if "kicpa_trainee" in EXCLUDE_SOURCES and _TRAINEE.search(job.title):
        return False  # 다른 사이트에 올라온 수습 공고도 제외
    if EXCLUDE_PARTNER and _PARTNER.search(job.title):
        return False
    if kicpa_too_old(job):
        return False
    if MIN_CAREER_YEARS > 0:
        y = job_min_years(job)
        if y is not None and y < MIN_CAREER_YEARS:
            return False
    return True
