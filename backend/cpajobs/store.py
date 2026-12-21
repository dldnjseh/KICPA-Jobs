"""공고 저장소 (JSON 파일 하나). 공고 수가 수백 건 수준이라 DB 없이 충분합니다."""
from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path

from .models import Job, RawJob
from .text import dedupe_key, today

DEFAULT_PATH = Path(os.environ.get("CPAJOBS_DATA", Path(__file__).resolve().parents[2] / "data" / "jobs.json"))

# 목록에서 사라진 공고를 며칠 뒤에 내릴지
STALE_DAYS = 3


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


class Store:
    def __init__(self, path: Path | str = DEFAULT_PATH):
        self.path = Path(path)
        self.jobs: dict[str, Job] = {}
        self.seeded = False
        self.updated_at: str | None = None
        self.last_digest: str | None = None  # 마지막 하루 요약 알림을 보낸 날짜 (KST, YYYY-MM-DD)
        if self.path.exists():
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.seeded = data.get("seeded", False)
            self.updated_at = data.get("updated_at")
            self.last_digest = data.get("last_digest")
            for d in data.get("jobs", []):
                job = Job.from_dict(d)
                self.jobs[job.id] = job
        self._reindex()

    # ---- 색인 ----
    def _reindex(self) -> None:
        self._by_link: dict[str, str] = {}
        self._by_key: dict[str, str] = {}
        for job in self.jobs.values():
            self._by_key[dedupe_key(job.title, job.company)] = job.id
            for link in job.links:
                self._by_link[f"{link['source']}:{link['source_id']}"] = job.id

    def known_link_ids(self) -> set[str]:
        return set(self._by_link)

    # ---- 병합 ----
    def upsert(self, raw: RawJob, seen_at: str) -> tuple[Job, bool]:
        """공고를 넣거나 갱신. (job, 새 공고 여부) 반환."""
        link_key = f"{raw.source}:{raw.source_id}"
        dkey = dedupe_key(raw.title, raw.company)
        job_id = self._by_link.get(link_key) or self._by_key.get(dkey)
        is_new = job_id is None
        if is_new:
            job = Job(id=dkey, title=raw.title, company=raw.company, first_seen=seen_at)
            self.jobs[job.id] = job
        else:
            job = self.jobs[job_id]

        # 비어 있는 항목은 다른 사이트 정보로 채움
        for f in ("location", "career", "employment", "deadline"):
            val = getattr(raw, f)
            if val and not getattr(job, f):
                setattr(job, f, val)
        if raw.industry and not job.industry_hint:
            job.industry_hint = raw.industry
        if raw.posted_at and (not job.posted_at or raw.posted_at < job.posted_at):
            job.posted_at = raw.posted_at
        # 한공회 원문이 있으면 그 제목을 대표 제목으로
        if raw.source.startswith("kicpa"):
            job.title, job.company = raw.title, raw.company or job.company
        job.last_seen = seen_at

        link = {"source": raw.source, "source_id": raw.source_id, "url": raw.url}
        if not any(f"{l['source']}:{l['source_id']}" == link_key for l in job.links):
            job.links.append(link)
        self._by_link[link_key] = job.id
        self._by_key[dkey] = job.id
        return job, is_new

    def prune(self, now: str | None = None) -> int:
        """마감일이 지났거나 며칠째 목록에서 안 보이는 공고 삭제."""
        now_dt = dt.datetime.fromisoformat(now or now_iso())
        cutoff = (now_dt - dt.timedelta(days=STALE_DAYS)).isoformat()
        t = today().isoformat()
        drop = [
            j.id
            for j in self.jobs.values()
            if (j.deadline and j.deadline < t) or (j.last_seen and j.last_seen < cutoff)
        ]
        for jid in drop:
            del self.jobs[jid]
        if drop:
            self._reindex()
        return len(drop)

    def unnotified(self) -> list[Job]:
        """알림 대상: 아직 안 보냈고 노출 조건(filters.passes)을 통과한 공고."""
        from .filters import passes

        return sorted((j for j in self.jobs.values() if not j.notified and passes(j)), key=lambda j: j.first_seen)

    def visible_jobs(self) -> list[Job]:
        """웹·앱에 보여 줄 공고 (조건에 안 맞는 공고는 저장만 하고 숨김)."""
        from .filters import passes

        return [j for j in self.sorted_jobs() if passes(j)]

    def sorted_jobs(self) -> list[Job]:
        return sorted(
            self.jobs.values(),
            key=lambda j: (j.posted_at or j.first_seen[:10], j.first_seen),
            reverse=True,
        )

    def save(self) -> None:
        self.updated_at = now_iso()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "updated_at": self.updated_at,
            "seeded": self.seeded,
            "last_digest": self.last_digest,
            "jobs": [j.to_dict() for j in self.sorted_jobs()],
        }
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.path)
