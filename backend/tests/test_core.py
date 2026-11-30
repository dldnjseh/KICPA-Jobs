"""오프라인 테스트: 저장해 둔 실제 페이지(2026-11-30)로 파서·필터·중복제거를 검증합니다."""
import datetime as dt
import json
from pathlib import Path

import pytest

from cpajobs import notify
from cpajobs.export import public_payload
from cpajobs.models import RawJob
from cpajobs.sources import jobkorea, kicpa, saramin
from cpajobs.store import Store
from cpajobs.text import dedupe_key, is_cpa_job, parse_date

FX = Path(__file__).parent / "fixtures"


def read(name):
    return (FX / name).read_text(encoding="utf-8")


def test_kicpa_list_and_detail():
    rows = kicpa.parse_list(read("kicpa_cpa_list.html"))
    assert len(rows) == 20
    assert rows[0]["source_id"] == "1795768309528"
    assert rows[0]["company"] == "BDO 성현회계법인"
    assert rows[0]["posted_at"] == "2026-11-30"
    d = kicpa.parse_detail(read("kicpa_detail.html"))
    assert d["deadline"] == "2026-12-31"
    assert d["career"] == "3~5년"
    assert "강남구" in d["location"]


def test_kicpa_trainee_list():
    rows = kicpa.parse_list(read("kicpa_trainee_list.html"))
    assert rows and rows[0]["status"] == "채용중"
    assert rows[0]["employment"] == "풀타임"


def test_saramin_and_jobkorea_parsers():
    s = saramin.parse_search(read("saramin_search.html"))
    assert len(s) == 40 and all(j.url.startswith("https://www.saramin.co.kr/") for j in s)
    jk = jobkorea.parse_search(read("jobkorea_search.html"))
    assert len(jk) >= 20
    assert any("공인회계사" in j.title for j in jk)
    assert all(j.company for j in jk)


@pytest.mark.parametrize(
    "title,company,expected",
    [
        ("CPA마케터/바이럴 광고/SNS마케팅", "㈜오즈", False),
        ("퍼포먼스 마케터(CPA) 모집", "㈜글루마케팅", False),
        ("세무회계사무소 파트타임 아르바이트 구인", "강희진회계사무소", False),
        ("컨설팅부문 내부감사 공인회계사 경력직", "한영회계법인", True),
        ("[대기업 계열사] 회계사(KICPA) 담당자 채용", "(주)맨토스파워", True),
        ("[삼일회계법인] Tax LoS Tax 경력직 Full-time 모집", "삼일회계법인", True),
        ("수습CPA 모집", "OO회계법인", True),
    ],
)
def test_is_cpa_job(title, company, expected):
    assert is_cpa_job(title, company) is expected


def test_parse_date():
    ref = dt.date(2026, 11, 30)
    assert parse_date("2026.11.30", ref) == "2026-11-30"
    assert parse_date("등록일 26/11/30", ref) == "2026-11-30"
    assert parse_date("~ 12/30(수)", ref) == "2026-12-30"
    assert parse_date("~ 01/05(월)", ref) == "2027-01-05"
    assert parse_date("상시채용", ref) is None


def test_dedupe_across_sites(tmp_path):
    a = RawJob("kicpa_trainee", "1", "[리드넘버 회계법인] 수습 회계사 채용 (5,400)", "리드넘버 회계법인", "u1")
    b = RawJob("jobkorea", "2", "[리드넘버 회계법인] 수습 회계사 채용 (5,400)", "리드넘버회계법인", "u2", career="신입")
    assert dedupe_key(a.title, a.company) == dedupe_key(b.title, b.company)
    st = Store(tmp_path / "jobs.json")
    now = "2026-11-30T00:00:00+00:00"
    _, new1 = st.upsert(a, now)
    job, new2 = st.upsert(b, now)
    assert new1 and not new2
    assert len(st.jobs) == 1 and job.career == "신입" and len(job.links) == 2
    st.save()
    assert len(Store(tmp_path / "jobs.json").jobs) == 1


def test_first_run_does_not_notify(tmp_path, monkeypatch):
    st = Store(tmp_path / "jobs.json")
    st.upsert(RawJob("saramin", "9", "회계사 채용", "A회계법인", "u"), "2026-11-30T00:00:00+00:00")
    assert notify.notify_new(st) == 0  # 첫 실행: 시드만
    assert st.seeded and not st.unnotified()

    sent = []
    monkeypatch.setattr(notify.kakao, "is_configured", lambda: True)
    monkeypatch.setattr(notify.kakao, "access_token", lambda: "T")
    monkeypatch.setattr(notify.kakao, "send_text", lambda tok, text, url, *a: sent.append((text, url)))
    st.upsert(RawJob("jobkorea", "10", "신입 공인회계사 모집", "B회계법인", "u2"), "2026-11-30T01:00:00+00:00")
    assert notify.notify_new(st) == 1
    assert "신입 공인회계사 모집" in sent[0][0] and "#job-" in sent[0][1]
    assert len(sent[0][0]) <= 200


def test_public_payload_shape(tmp_path):
    st = Store(tmp_path / "jobs.json")
    st.upsert(RawJob("kicpa_cpa", "1", "경력회계사", "C회계법인", "u1"), "2026-11-30T00:00:00+00:00")
    st.upsert(RawJob("kicpa_cpa", "2", "경력회계사", "C회계법인", "u0"), "2026-11-30T00:00:00+00:00")
    p = json.loads(json.dumps(public_payload(st), ensure_ascii=False))
    assert p["count"] == 1 and "notified" not in p["jobs"][0]
    assert p["jobs"][0]["links"] == [{"source": "kicpa_cpa", "url": "u1"}]


def test_expired_postings_are_not_readded(tmp_path, monkeypatch):
    """마감 지난 공고가 목록에 남아 있어도 매번 새 공고로 잡히지 않아야 함."""
    from cpajobs import collect as col

    expired = RawJob("kicpa_cpa", "1", "경력회계사", "D회계법인", "u", deadline="2000-01-01")
    live = RawJob("kicpa_cpa", "2", "수습회계사", "E회계법인", "u2", deadline="2999-12-31")
    monkeypatch.setattr(col, "COLLECTORS", {"kicpa": lambda known_ids: [expired, live]})
    st = Store(tmp_path / "jobs.json")
    r1 = col.run_collect(st)
    r2 = col.run_collect(st)
    assert [j.title for j in r1.new_jobs] == ["수습회계사"]
    assert r2.new_jobs == [] and r2.pruned == 0
