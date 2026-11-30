"""카카오톡 '나에게 보내기' (Kakao REST API, talk_message 권한).

필요한 값 (환경변수):
- KAKAO_REST_API_KEY   : 카카오 개발자 앱의 REST API 키
- KAKAO_CLIENT_SECRET  : (앱에서 Client Secret 을 켠 경우만)
- KAKAO_REDIRECT_URI   : 앱에 등록한 Redirect URI (기본 https://localhost:3000/oauth)
- KAKAO_REFRESH_TOKEN  : 최초 1회 `python -m cpajobs kakao-login` 으로 받은 값
- KAKAO_TOKEN_FILE     : 갱신된 토큰을 저장할 파일 (기본 data/kakao_token.json, git 에 올리지 않음)

리프레시 토큰은 약 2개월 유효하고, 만료 1개월 전부터는 토큰 갱신 시 새 리프레시 토큰이 함께 옵니다.
새 토큰은 KAKAO_TOKEN_FILE 에 저장되며, GitHub Actions 에서는 워크플로가 이 파일로 Secret 을 갱신합니다.
"""
from __future__ import annotations

import json
import os
import urllib.parse
from pathlib import Path

import requests

AUTH_URL = "https://kauth.kakao.com/oauth/authorize"
TOKEN_URL = "https://kauth.kakao.com/oauth/token"
MEMO_URL = "https://kapi.kakao.com/v2/api/talk/memo/default/send"
DEFAULT_REDIRECT = "https://localhost:3000/oauth"


class KakaoError(RuntimeError):
    pass


def _token_file() -> Path:
    default = Path(__file__).resolve().parents[2] / "data" / "kakao_token.json"
    return Path(os.environ.get("KAKAO_TOKEN_FILE", default))


def _client_params() -> dict:
    key = os.environ.get("KAKAO_REST_API_KEY")
    if not key:
        raise KakaoError("KAKAO_REST_API_KEY 가 설정되지 않았습니다.")
    params = {"client_id": key}
    if os.environ.get("KAKAO_CLIENT_SECRET"):
        params["client_secret"] = os.environ["KAKAO_CLIENT_SECRET"]
    return params


def is_configured() -> bool:
    return bool(os.environ.get("KAKAO_REST_API_KEY")) and (
        bool(os.environ.get("KAKAO_REFRESH_TOKEN")) or _token_file().exists()
    )


def authorize_url() -> str:
    q = {
        "client_id": _client_params()["client_id"],
        "redirect_uri": os.environ.get("KAKAO_REDIRECT_URI", DEFAULT_REDIRECT),
        "response_type": "code",
        "scope": "talk_message",
    }
    return AUTH_URL + "?" + urllib.parse.urlencode(q)


def _save(tokens: dict) -> None:
    path = _token_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(tokens, ensure_ascii=False), encoding="utf-8")


def _load_refresh_token() -> str:
    path = _token_file()
    if path.exists():
        tok = json.loads(path.read_text(encoding="utf-8")).get("refresh_token")
        if tok:
            return tok
    tok = os.environ.get("KAKAO_REFRESH_TOKEN")
    if not tok:
        raise KakaoError("리프레시 토큰이 없습니다. `python -m cpajobs kakao-login` 을 먼저 실행하세요.")
    return tok


def exchange_code(code: str) -> dict:
    """인가 코드 → 토큰. 최초 1회."""
    data = {
        **_client_params(),
        "grant_type": "authorization_code",
        "redirect_uri": os.environ.get("KAKAO_REDIRECT_URI", DEFAULT_REDIRECT),
        "code": code,
    }
    resp = requests.post(TOKEN_URL, data=data, timeout=15)
    if resp.status_code != 200:
        raise KakaoError(f"토큰 발급 실패: {resp.text}")
    tokens = resp.json()
    _save({"refresh_token": tokens["refresh_token"]})
    return tokens


def access_token() -> str:
    refresh = _load_refresh_token()
    data = {**_client_params(), "grant_type": "refresh_token", "refresh_token": refresh}
    resp = requests.post(TOKEN_URL, data=data, timeout=15)
    if resp.status_code != 200:
        raise KakaoError(f"토큰 갱신 실패(다시 kakao-login 필요할 수 있음): {resp.text}")
    tokens = resp.json()
    if tokens.get("refresh_token"):
        # 새 리프레시 토큰 발급됨 → 저장 (GitHub 모드에서는 워크플로가 Secret 을 갱신)
        _save({"refresh_token": tokens["refresh_token"], "rotated": True})
    return tokens["access_token"]


def send_text(token: str, text: str, link_url: str, button_title: str = "공고 보기") -> None:
    template = {
        "object_type": "text",
        "text": text[:200],  # 텍스트 템플릿 최대 200자
        "link": {"web_url": link_url, "mobile_web_url": link_url},
        "button_title": button_title,
    }
    resp = requests.post(
        MEMO_URL,
        headers={"Authorization": f"Bearer {token}"},
        data={"template_object": json.dumps(template, ensure_ascii=False)},
        timeout=15,
    )
    if resp.status_code != 200 or resp.json().get("result_code") != 0:
        raise KakaoError(f"메시지 전송 실패: {resp.status_code} {resp.text}")
