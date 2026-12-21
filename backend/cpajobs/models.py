"""공고 데이터 모델."""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Optional


@dataclass
class RawJob:
    """수집기가 한 사이트에서 읽어 온 공고 한 건."""

    source: str  # kicpa_cpa, kicpa_trainee, saramin, jobkorea
    source_id: str  # 사이트 내부 고유번호
    title: str
    company: str
    url: str
    location: str = ""
    career: str = ""  # 경력 조건 (예: 신입, 경력 3~5년)
    employment: str = ""  # 고용형태 (정규직, Full Time 등)
    deadline: Optional[str] = None  # YYYY-MM-DD, 상시채용이면 None
    posted_at: Optional[str] = None  # YYYY-MM-DD
    industry: str = ""  # 사이트가 주는 업종 (사람인 등), 없으면 빈 값

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Job:
    """중복 제거 후 서비스에 노출되는 공고."""

    id: str
    title: str
    company: str
    location: str = ""
    career: str = ""
    employment: str = ""
    deadline: Optional[str] = None
    posted_at: Optional[str] = None
    first_seen: str = ""  # ISO8601 (UTC)
    last_seen: str = ""
    notified: bool = False
    industry_hint: str = ""  # 사이트가 준 업종 (분류 보조용)
    links: list[dict] = field(default_factory=list)  # [{source, source_id, url}]

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Job":
        known = {k: d[k] for k in cls.__dataclass_fields__ if k in d}
        return cls(**known)


SOURCE_LABELS = {
    "kicpa_cpa": "한공회 구인(CPA)",
    "kicpa_trainee": "한공회 구인(수습CPA)",
    "saramin": "사람인",
    "jobkorea": "잡코리아",
}
