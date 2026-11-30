"""모든 사이트에서 수집 → 회계사 공고만 남기기 → 중복 제거 → 저장."""
from __future__ import annotations

import logging
from dataclasses import dataclass, field

from .models import Job
from .sources import COLLECTORS
from .store import Store, now_iso
from .text import is_cpa_job, today

log = logging.getLogger(__name__)


@dataclass
class CollectResult:
    new_jobs: list[Job] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)
    errors: dict[str, str] = field(default_factory=dict)
    pruned: int = 0


def run_collect(store: Store, only: list[str] | None = None) -> CollectResult:
    result = CollectResult()
    seen_at = now_iso()
    known = store.known_link_ids()
    t = today().isoformat()
    for name, collect in COLLECTORS.items():
        if only and name not in only:
            continue
        try:
            raws = collect(known_ids=known)
        except Exception as exc:  # 한 사이트가 실패해도 나머지는 계속
            log.exception("%s 수집 실패", name)
            result.errors[name] = str(exc)
            continue
        kept = 0
        for raw in raws:
            # 한공회 구인 게시판은 전부 회계사 공고. 일반 구인 사이트는 관련 공고만 남김.
            if not raw.source.startswith("kicpa") and not is_cpa_job(raw.title, raw.company):
                continue
            # 마감이 지났는데 목록에 남아 있는 공고는 넣지 않음 (매번 '새 공고'로 알림 가는 것 방지)
            if raw.deadline and raw.deadline < t:
                continue
            job, is_new = store.upsert(raw, seen_at)
            kept += 1
            if is_new:
                result.new_jobs.append(job)
        result.counts[name] = kept
        log.info("%s: %d건 수집, 회계사 공고 %d건", name, len(raws), kept)
    if not result.errors or len(result.errors) < len(COLLECTORS):
        result.pruned = store.prune(seen_at)
    return result
