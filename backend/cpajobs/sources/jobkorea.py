"""잡코리아 수집기 (검색 결과 페이지 /Search/, robots.txt 허용 경로).

잡코리아 목록에는 마감일이 없어서 deadline 은 비워 둡니다(원문 링크에서 확인).
화면 구조가 바뀌면 parse_search 만 고치면 됩니다.
"""
from __future__ import annotations

import re

from bs4 import BeautifulSoup

from .. import http
from ..models import RawJob
from ..text import clean

KEYWORDS = ["공인회계사"]
SEARCH_URL = "https://www.jobkorea.co.kr/Search/"
VIEW_URL = "https://www.jobkorea.co.kr/Recruit/GI_Read/{}"
_GI = re.compile(r"/Recruit/GI_Read/(\d+)")


def _has_class(el, fragment: str) -> bool:
    return any(fragment in c for c in (el.get("class") or []))


def parse_search(html: str) -> list[RawJob]:
    soup = BeautifulSoup(html, "lxml")
    jobs = []
    for card in soup.select('[data-sentry-component="CardJob"]'):
        title_a = card.select_one('a[data-sentry-component="Title"]')
        if title_a is None:
            continue
        m = _GI.search(title_a.get("href", ""))
        if not m:
            continue
        spans = card.find_all("span")
        company = next((clean(s.get_text()) for s in spans if _has_class(s, "text-typo-b2-16")), "")
        location = next((clean(s.get_text()) for s in spans if _has_class(s, "text-typo-b4-14")), "")
        career = next(
            (
                clean(s.get_text())
                for s in spans
                if _has_class(s, "text-typo-c1-13") and re.search(r"경력|신입", s.get_text())
            ),
            "",
        )
        jobs.append(
            RawJob(
                source="jobkorea",
                source_id=m.group(1),
                title=clean(title_a.get_text(" ")),
                company=company,
                url=VIEW_URL.format(m.group(1)),
                location=location,
                career=career,
            )
        )
    return jobs


def collect(known_ids: set[str] | None = None, max_pages: int = 3) -> list[RawJob]:
    jobs: list[RawJob] = []
    for kw in KEYWORDS:
        for page in range(1, max_pages + 1):
            html = http.get(SEARCH_URL, params={"stext": kw, "tabType": "recruit", "Page_No": str(page)}).text
            page_jobs = parse_search(html)
            jobs += page_jobs
            if len(page_jobs) < 20:
                break
    return jobs
