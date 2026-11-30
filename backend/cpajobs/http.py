"""공용 HTTP 클라이언트: 느린 요청 간격, 재시도, 브라우저 유사 User-Agent."""
from __future__ import annotations

import time

import requests

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/130.0 Safari/537.36 cpa-jobs-collector"
)

_session = requests.Session()
_session.headers.update({"User-Agent": USER_AGENT, "Accept-Language": "ko-KR,ko;q=0.9"})

# 같은 사이트에 연속 요청할 때 최소 간격(초). 사이트 부담을 줄이기 위함.
REQUEST_INTERVAL = 1.5
_last_request: dict[str, float] = {}


def get(url: str, params: dict | None = None, timeout: int = 20, retries: int = 2) -> requests.Response:
    host = requests.utils.urlparse(url).netloc
    wait = REQUEST_INTERVAL - (time.monotonic() - _last_request.get(host, 0))
    if wait > 0:
        time.sleep(wait)
    last_exc: Exception | None = None
    for attempt in range(retries + 1):
        try:
            resp = _session.get(url, params=params, timeout=timeout)
            _last_request[host] = time.monotonic()
            resp.raise_for_status()
            return resp
        except requests.RequestException as exc:  # 네트워크 오류 시 재시도
            last_exc = exc
            time.sleep(2 * (attempt + 1))
    assert last_exc is not None
    raise last_exc
