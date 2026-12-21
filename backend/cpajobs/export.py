"""웹사이트·안드로이드 앱이 읽는 공개 JSON(API) 생성.

형식 (api/jobs.json):
{
  "updated_at": "2026-11-30T05:00:00+00:00",
  "count": 123,
  "sources": {"kicpa_cpa": "한공회 구인(CPA)", ...},
  "jobs": [{"id", "title", "company", "industry", "location", "career", "employment",
            "deadline", "posted_at", "first_seen", "links": [{"source", "url"}]}]
}
"""
from __future__ import annotations

import json
from pathlib import Path

from .industry import classify
from .titles import clean_title
from .models import SOURCE_LABELS
from .store import Store

PUBLIC_FIELDS = ("id", "title", "company", "location", "career", "employment", "deadline", "posted_at", "first_seen")


def public_payload(store: Store) -> dict:
    jobs = []
    for j in store.visible_jobs():
        d = {f: getattr(j, f) for f in PUBLIC_FIELDS}
        d["industry"] = classify(j.company, j.title, j.industry_hint)
        d["title"] = clean_title(j.title, j.company)
        # 같은 사이트에 재게시된 공고는 링크 하나만 노출
        by_source: dict[str, str] = {}
        for l in j.links:
            by_source.setdefault(l["source"], l["url"])  # 목록 최신순이라 처음 본 링크가 최신
        d["links"] = [{"source": s, "url": u} for s, u in by_source.items()]
        jobs.append(d)
    return {"updated_at": store.updated_at, "count": len(jobs), "sources": SOURCE_LABELS, "jobs": jobs}


def write_api(store: Store, out_dir: Path | str) -> Path:
    out = Path(out_dir) / "api" / "jobs.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(public_payload(store), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return out
