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
    st.upsert(RawJob("jobkorea", "10", "경력 공인회계사 모집", "B회계법인", "u2"), "2026-11-30T01:00:00+00:00")
    assert notify.notify_new(st) == 1
    assert "경력 공인회계사 모집" in sent[0][0] and "#job-" in sent[0][1]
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


@pytest.mark.parametrize(
    "career,title,source,expected",
    [
        ("5~10년", "경력회계사 채용", "kicpa_cpa", True),
        ("3~5년", "3~4년차 KICPA 채용", "kicpa_cpa", False),
        ("경력5년↑", "세무팀 PM(회계사)", "saramin", True),
        ("경력2년↑", "Tax 경력직", "saramin", False),
        ("신입 지원 가능", "AICPA 인턴", "jobkorea", False),
        ("무관", "[현무회계법인] 파트너(개업) 회계사 초빙", "kicpa_cpa", False),
        ("무관", "회계법인 파트너 모집공고(독립채산제)", "kicpa_cpa", False),
        ("무관", "[반석회계법인] 개업회계사님을 모십니다.", "kicpa_cpa", False),
        ("무관", "[한미회계법인 4본부] 경력직 회계사 채용", "kicpa_cpa", True),
        ("무관", "[현대회계법인] 경력2년이상 공인회계사 모집", "kicpa_cpa", False),
        ("", "[광교회계법인] 수습공인회계사 모집", "kicpa_trainee", False),
        ("경력무관", "[리드넘버 회계법인] 수습 회계사 채용", "jobkorea", False),
        ("경력 3~5년", "2026년 삼천리 회계 부문 경력사원 모집", "saramin", False),
    ],
)
def test_filters(career, title, source, expected):
    from cpajobs.filters import passes
    from cpajobs.models import Job

    job = Job(id="x", title=title, company="C", career=career, links=[{"source": source, "source_id": "1", "url": "u"}])
    assert passes(job) is expected


def test_daily_digest(tmp_path, monkeypatch):
    from cpajobs.models import Job

    st = Store(tmp_path / "jobs.json")
    st.seeded = True
    for i in range(30):
        st.upsert(RawJob("saramin", str(i), f"경력 공인회계사 모집 {i}번 재무팀 시니어 매니저급", f"회사{i}", "u",
                         career="경력5년↑", deadline="2026-12-31"), "2026-11-30T00:00:00+00:00")
    st.upsert(RawJob("kicpa_trainee", "t", "수습회계사 모집", "D회계법인", "u"), "2026-11-30T00:00:00+00:00")
    sent = []
    monkeypatch.setattr(notify.kakao, "is_configured", lambda: True)
    monkeypatch.setattr(notify.kakao, "access_token", lambda: "T")
    monkeypatch.setattr(notify.kakao, "send_text", lambda tok, text, url, *a: sent.append(text))

    monkeypatch.setattr(notify, "digest_due", lambda store: False)  # 17시 전: 쌓아 둠
    assert notify.notify_digest(st) == 0 and len(st.unnotified()) == 30

    monkeypatch.setattr(notify, "digest_due", lambda store: True)  # 17시 이후 첫 실행
    n = notify.notify_digest(st)
    assert n == len(sent) and 1 < n <= notify.MAX_INDIVIDUAL
    assert sent[0].startswith("[회계사 채용공고]") and "새 공고 30건" in sent[0]
    assert all(len(t) <= 200 for t in sent)
    assert not any("수습" in t for t in sent)  # 제외 조건 공고는 알림 안 감
    assert st.unnotified() == [] and st.last_digest


def test_digest_due_once_per_day(tmp_path):
    from cpajobs.text import today

    st = Store(tmp_path / "jobs.json")
    assert not notify.digest_due(st, now_kst_hour=16)
    assert notify.digest_due(st, now_kst_hour=17)
    st.last_digest = today().isoformat()
    assert not notify.digest_due(st, now_kst_hour=18)


def test_industry_classify():
    from cpajobs.industry import classify
    assert classify("삼정KPMG", "Tax 본부 경력직") == "회계법인"
    assert classify("딜로이트 안진회계법인", "x") == "회계법인"
    assert classify("함께하는세무회계", "회계사 채용") == "세무법인"
    assert classify("한국신용평가(주)", "연구원 채용") == "금융"
    assert classify("퓨처컨설팅(주)", "[코스닥 상장 바이오기업] 재무회계 총괄") == "제약·바이오"
    assert classify("(주)맨토스파워", "[대기업] 회계사 채용") == "일반기업"
    assert classify("어떤회사", "회계사 채용", hint="헤드헌팅") == "일반기업"
    assert classify("어떤회사", "회계사 채용", hint="전자") == "제조"


def test_clean_title_removes_firm_name():
    from cpajobs.titles import clean_title
    assert clean_title("[삼정KPMG] Tax 3 본부 경력직 회계사 채용", "삼정KPMG") == "Tax 3 본부 경력직 회계사 채용"
    assert clean_title("[다산회계법인 4본부] 회계사 모집", "다산회계법인") == "[4본부] 회계사 모집"
    assert clean_title("삼지회계법인, 개업 회계사 모집", "삼지회계법인 성수분실") == "개업 회계사 모집"
    assert clean_title("[딜로이트 안진회계법인]세무자문부문 경력", "안진회계법인") == "세무자문부문 경력"
    # 다른 회계법인을 말하는 문장은 건드리지 않음
    assert clean_title("회계법인 및 자산운용사에서 수습 회계사 모집", "하나회계법인") == "회계법인 및 자산운용사에서 수습 회계사 모집"
    assert clean_title("[대기업] 회계사 채용", "(주)맨토스파워") == "[대기업] 회계사 채용"


def test_kicpa_older_than_7_days_excluded():
    from datetime import date
    from cpajobs.filters import kicpa_too_old
    from cpajobs.models import Job
    k = [{"source": "kicpa_cpa", "source_id": "1", "url": "u"}]
    s = [{"source": "saramin", "source_id": "1", "url": "u"}]
    today = date(2026, 12, 22)
    assert kicpa_too_old(Job(id="a", title="t", company="c", posted_at="2026-12-15", links=k), today)  # 만 7일
    assert not kicpa_too_old(Job(id="b", title="t", company="c", posted_at="2026-12-16", links=k), today)
    assert not kicpa_too_old(Job(id="c", title="t", company="c", posted_at="2026-12-01", links=s), today)
