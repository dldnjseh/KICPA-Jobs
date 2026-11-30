"""한국공인회계사회 알림마당 > 구인 정보 수집기.

- 구인(CPA):     /home/jobOffrSrchGnrl/list.face?ijJobSep=1
- 구인(수습CPA): /home/jobOffrSrchNewGnrl/list.face?ijEmpSep=all
robots.txt 는 전체 허용(Allow: /) 입니다.
"""
from __future__ import annotations

import logging
import re

from bs4 import BeautifulSoup

from .. import http
from ..models import RawJob
from ..text import clean, parse_date

log = logging.getLogger(__name__)

BASE = "https://www.kicpa.or.kr"

BOARDS = {
    "kicpa_cpa": {
        "list": BASE + "/home/jobOffrSrchGnrl/list.face",
        "detail": BASE + "/home/jobOffrSrchGnrl/detail.face",
        "params": {"ijJobSep": "1", "listCnt": "20"},
    },
    "kicpa_trainee": {
        "list": BASE + "/home/jobOffrSrchNewGnrl/list.face",
        "detail": BASE + "/home/jobOffrSrchNewGnrl/detail.face",
        "params": {"ijEmpSep": "all", "listCnt": "20"},
    },
}

_DETAIL_ID = re.compile(r"fn_detail\('(\d+)'\)")


def parse_list(html: str) -> list[dict]:
    """목록 페이지 HTML → [{source_id, title, company, location, posted_at, status, employment}]"""
    soup = BeautifulSoup(html, "lxml")
    table = soup.select_one("table.table_st02")
    if table is None:
        return []
    headers = [clean(th.get_text()) for th in table.select("thead th")]
    rows = []
    for tr in table.select("tbody tr"):
        tds = tr.find_all("td")
        a = tr.select_one("a.subject_title")
        if a is None or len(tds) != len(headers):
            continue
        m = _DETAIL_ID.search(a.get("onclick", ""))
        if not m:
            continue
        cells = {h: clean(td.get_text(" ")) for h, td in zip(headers, tds)}
        rows.append(
            {
                "source_id": m.group(1),
                "title": clean(a.get_text(" ")),
                "company": cells.get("회사명", ""),
                "location": " ".join(dict.fromkeys(cells.get("지역", "").split())),
                "posted_at": parse_date(cells.get("등록일자", "")),
                "status": cells.get("구직완료 구분", ""),
                "employment": cells.get("고용형태", ""),
            }
        )
    return rows


def parse_detail(html: str) -> dict:
    """상세 페이지 HTML → {deadline, career, employment, location, status}"""
    soup = BeautifulSoup(html, "lxml")
    fields: dict[str, str] = {}
    for th in soup.select("table th"):
        td = th.find_next_sibling("td")
        if td is not None:
            fields[clean(th.get_text())] = clean(td.get_text(" "))
    return {
        "deadline": parse_date(fields.get("마감일", "")),
        "career": fields.get("경력", ""),
        "employment": fields.get("고용형태", ""),
        "location": " ".join(dict.fromkeys(fields.get("근무지역", "").split())),
        "status": fields.get("구직완료구분", ""),
    }


def collect(known_ids: set[str] | None = None, max_pages: int = 3) -> list[RawJob]:
    known_ids = known_ids or set()
    jobs: list[RawJob] = []
    for source, board in BOARDS.items():
        for page in range(1, max_pages + 1):
            html = http.get(board["list"], params={**board["params"], "page": str(page)}).text
            rows = parse_list(html)
            if not rows:
                break
            for row in rows:
                detail_url = f"{board['detail']}?ijIdNum={row['source_id']}"
                extra = {}
                # 처음 보는 공고만 상세 페이지를 열어 마감일·경력을 가져옵니다.
                if f"{source}:{row['source_id']}" not in known_ids:
                    try:
                        extra = parse_detail(http.get(detail_url).text)
                    except Exception as exc:  # 상세 실패해도 목록 정보로 저장
                        log.warning("KICPA 상세 실패 %s: %s", detail_url, exc)
                status = extra.get("status") or row["status"]
                if "완료" in status or "마감" in status:
                    continue
                jobs.append(
                    RawJob(
                        source=source,
                        source_id=row["source_id"],
                        title=row["title"],
                        company=row["company"],
                        url=detail_url,
                        location=extra.get("location") or row["location"],
                        career=extra.get("career", ""),
                        employment=extra.get("employment") or row["employment"],
                        deadline=extra.get("deadline"),
                        posted_at=row["posted_at"],
                    )
                )
            if len(rows) < 20:
                break
    return jobs
