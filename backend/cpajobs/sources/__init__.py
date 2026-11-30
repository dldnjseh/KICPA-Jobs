"""사이트별 수집기 목록.

새 사이트를 추가하려면 collect(known_ids) -> list[RawJob] 함수를 가진 모듈을 만들고 여기에 등록하세요.
제외한 사이트(2026-11-30 확인):
- 원티드: robots.txt 가 /api/, /search 를 막고 있음
- 인크루트: robots.txt 가 일반 수집기를 전체 차단(Disallow: /)
- 리멤버: 자동 접속을 Cloudflare 로 차단(403)
"""
from . import jobkorea, kicpa, saramin

COLLECTORS = {
    "kicpa": kicpa.collect,
    "saramin": saramin.collect,
    "jobkorea": jobkorea.collect,
}
