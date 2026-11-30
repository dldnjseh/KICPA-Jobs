"""문자열 정리, 날짜 파싱, 회계사 공고 여부 판별, 중복 키 생성."""
from __future__ import annotations

import datetime as dt
import hashlib
import re

_WS = re.compile(r"\s+")


def clean(s: str | None) -> str:
    return _WS.sub(" ", (s or "").replace("\xa0", " ").replace("&nbsp", " ")).strip()


def today() -> dt.date:
    # 서비스는 한국 시간 기준
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date()


def parse_date(s: str | None, ref: dt.date | None = None) -> str | None:
    """'2026.11.30', '26/11/30', '~ 12/30(수)', '2026-12-31' 등을 YYYY-MM-DD 로."""
    s = clean(s)
    if not s:
        return None
    ref = ref or today()
    m = re.search(r"(20\d{2})[.\-/](\d{1,2})[.\-/](\d{1,2})", s)
    if m:
        y, mo, d = map(int, m.groups())
    else:
        m = re.search(r"\b(\d{2})[./](\d{1,2})[./](\d{1,2})\b", s)
        if m:
            y, mo, d = 2000 + int(m.group(1)), int(m.group(2)), int(m.group(3))
        else:
            m = re.search(r"(\d{1,2})[./](\d{1,2})", s)
            if not m:
                return None
            mo, d = int(m.group(1)), int(m.group(2))
            y = ref.year
            # 마감일이 '1/5' 처럼 내년인 경우
            try:
                if dt.date(y, mo, d) < ref - dt.timedelta(days=60):
                    y += 1
            except ValueError:
                return None
    try:
        return dt.date(y, mo, d).isoformat()
    except ValueError:
        return None


# ---- 회계사 공고 판별 -------------------------------------------------------
# 사람인·잡코리아 검색 결과에는 'CPA 마케팅(광고 단가)' 같은 엉뚱한 공고가 섞이므로 걸러냅니다.
_CPA_NEGATIVE = re.compile(
    r"마케터|마케팅|광고|퍼포먼스|바이럴|CPA\s*캠페인|CPS|CPC|애드|어필리에이트|제휴",
    re.IGNORECASE,
)
# '세무회계사무소' 의 '회계사' 는 공인회계사가 아님
_OFFICE = re.compile(r"회계사무(소|실)?")


def is_cpa_job(title: str, company: str = "") -> bool:
    """일반 구인 사이트 공고가 공인회계사 대상인지 판별."""
    if _CPA_NEGATIVE.search(title):
        return False
    t = _OFFICE.sub(" ", title)
    if re.search(r"회계사|KICPA|AICPA|USCPA|US\s*CPA|공인회계|(?<![A-Za-z])CPA(?![A-Za-z])", t, re.IGNORECASE):
        return True
    # 회계법인이 올린 감사·세무·자문 공고
    return "회계법인" in company and bool(
        re.search(r"감사|Audit|Tax|자문|딜|FAS|IPO|밸류|가치평가|Assurance", title, re.IGNORECASE)
    )


# ---- 중복 제거 키 -----------------------------------------------------------
_CORP_WORDS = re.compile(r"\(주\)|㈜|주식회사|\(유\)|유한회사|\(사\)|사단법인|회계법인|corp\.?|inc\.?|co\.,?\s*ltd\.?", re.I)
_BRACKETS = re.compile(r"[\[\(【<〈「].*?[\]\)】>〉」]")
_NON_WORD = re.compile(r"[^0-9a-z가-힣]")


def norm_company(company: str) -> str:
    c = _CORP_WORDS.sub("", company.lower())
    return _NON_WORD.sub("", c)


def norm_title(title: str, company: str = "") -> str:
    t = title.lower()
    t = _BRACKETS.sub(" ", t)  # [OO회계법인] 같은 머리말 제거
    nc = norm_company(company)
    t = _NON_WORD.sub("", t)
    if nc:
        t = t.replace(nc, "")
    for w in ("채용공고", "채용", "모집공고", "모집", "공고", "recruit", "hiring"):
        t = t.replace(w, "")
    return t


def dedupe_key(title: str, company: str) -> str:
    raw = f"{norm_company(company)}|{norm_title(title, company)}"
    return hashlib.sha1(raw.encode()).hexdigest()[:16]
