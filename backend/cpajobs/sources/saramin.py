"""사람인 수집기.

SARAMIN_ACCESS_KEY 환경변수가 있으면 사람인 공식 채용공고 API(oapi.saramin.co.kr)를 쓰고,
없으면 검색 결과 페이지(/zf_user/search/recruit, robots.txt 허용 경로)를 읽습니다.
공식 API 키 신청: https://oapi.saramin.co.kr/
"""
from __future__ import annotations

import datetime as dt
import logging
import os

from bs4 import BeautifulSoup

from .. import http
from ..models import RawJob
from ..text import clean, parse_date

log = logging.getLogger(__name__)

KEYWORDS = ["공인회계사", "회계사 KICPA"]
SEARCH_URL = "https://www.saramin.co.kr/zf_user/search/recruit"
VIEW_URL = "https://www.saramin.co.kr/zf_user/jobs/relay/view?rec_idx={}"
API_URL = "https://oapi.saramin.co.kr/job-search"


def parse_search(html: str) -> list[RawJob]:
    soup = BeautifulSoup(html, "lxml")
    jobs = []
    for item in soup.select("div.item_recruit"):
        rec_idx = item.get("value")
        a = item.select_one("h2.job_tit a")
        corp = item.select_one(".corp_name a") or item.select_one(".corp_name")
        if not rec_idx or a is None:
            continue
        conds = [clean(s.get_text(" ")) for s in item.select(".job_condition > span")]
        date_el = item.select_one(".job_date .date")
        day_el = item.select_one(".job_day")
        ind_el = item.select_one("a[href*='jobs/list/industry']")
        deadline_txt = clean(date_el.get_text()) if date_el else ""
        jobs.append(
            RawJob(
                source="saramin",
                source_id=rec_idx,
                title=clean(a.get("title") or a.get_text(" ")),
                company=clean(corp.get_text(" ")) if corp else "",
                url=VIEW_URL.format(rec_idx),
                location=conds[0] if len(conds) > 0 else "",
                career=conds[1] if len(conds) > 1 else "",
                employment=conds[3] if len(conds) > 3 else "",
                deadline=None if ("상시" in deadline_txt or "채용시" in deadline_txt) else parse_date(deadline_txt),
                posted_at=parse_date(day_el.get_text()) if day_el else None,
                industry=clean(ind_el.get_text()) if ind_el else "",
            )
        )
    return jobs


def _ts_to_date(ts) -> str | None:
    try:
        return dt.datetime.fromtimestamp(int(ts), dt.timezone(dt.timedelta(hours=9))).date().isoformat()
    except (TypeError, ValueError):
        return None


def parse_api(data: dict) -> list[RawJob]:
    jobs = []
    for j in data.get("jobs", {}).get("job", []):
        pos = j.get("position", {})
        exp_ts = j.get("expiration-timestamp")
        jobs.append(
            RawJob(
                source="saramin",
                source_id=str(j.get("id")),
                title=clean(pos.get("title")),
                company=clean(j.get("company", {}).get("detail", {}).get("name")),
                url=VIEW_URL.format(j.get("id")),
                location=clean(pos.get("location", {}).get("name", "")).replace("&gt;", ">"),
                career=clean(pos.get("experience-level", {}).get("name", "")),
                employment=clean(pos.get("job-type", {}).get("name", "")),
                deadline=_ts_to_date(exp_ts) if str(j.get("close-type", {}).get("code")) == "1" else None,
                posted_at=_ts_to_date(j.get("posting-timestamp")),
                industry=clean(pos.get("industry", {}).get("name", "")),
            )
        )
    return jobs


def collect(known_ids: set[str] | None = None, max_pages: int = 2) -> list[RawJob]:
    key = os.environ.get("SARAMIN_ACCESS_KEY")
    jobs: list[RawJob] = []
    for kw in KEYWORDS:
        if key:
            resp = http.get(API_URL, params={"access-key": key, "keywords": kw, "count": "110", "sort": "pd"})
            jobs += parse_api(resp.json())
            continue
        for page in range(1, max_pages + 1):
            html = http.get(
                SEARCH_URL,
                params={
                    "searchword": kw,
                    "searchType": "search",
                    "recruitPage": str(page),
                    "recruitPageCount": "40",
                    "recruitSort": "reg_dt",
                },
            ).text
            page_jobs = parse_search(html)
            jobs += page_jobs
            if len(page_jobs) < 40:
                break
    return jobs
