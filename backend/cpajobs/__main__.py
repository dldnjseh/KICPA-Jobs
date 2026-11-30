"""명령줄 사용법

  python -m cpajobs run [--out web] [--notify daily|instant|off] [--no-notify] [--only kicpa,saramin]
      수집 1회 + 알림(기본: 매일 17시 이후 하루치 목록 1회). --out 을 주면 <out>/api/jobs.json 생성.
  python -m cpajobs serve [--port 8000]
      API·웹 서버 + 30분마다 자동 수집 (서버 모드)
  python -m cpajobs kakao-login
      카카오 최초 로그인 (리프레시 토큰 발급)
  python -m cpajobs kakao-test
      나에게 테스트 메시지 보내기
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    p = argparse.ArgumentParser(prog="cpajobs")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--out")
    r.add_argument("--no-notify", action="store_true")
    r.add_argument("--only")
    r.add_argument("--notify", choices=["daily", "instant", "off"], default=os.environ.get("NOTIFY_MODE", "daily"),
                   help="daily: 매일 17시 이후 하루치 목록 1회 (기본), instant: 즉시, off: 보내지 않음")
    s = sub.add_parser("serve")
    s.add_argument("--port", type=int, default=int(os.environ.get("PORT", 8000)))
    sub.add_parser("kakao-login")
    sub.add_parser("kakao-test")
    args = p.parse_args(argv)

    if args.cmd == "run":
        from .pipeline import run_once

        summary = run_once(
            args.out,
            notify=not args.no_notify,
            only=args.only.split(",") if args.only else None,
            mode=args.notify,
        )
        print(json.dumps(summary, ensure_ascii=False))
        return 1 if summary["errors"] and not summary["per_source"] else 0

    if args.cmd == "serve":
        import uvicorn

        uvicorn.run("cpajobs.api:app", host="0.0.0.0", port=args.port)
        return 0

    from . import kakao

    if args.cmd == "kakao-login":
        print("1) 아래 주소를 브라우저에서 열고 카카오 로그인·동의를 하세요:\n")
        print("   " + kakao.authorize_url() + "\n")
        print("2) 이동한 주소(접속 오류 화면이어도 괜찮습니다)의 ?code= 뒤 값을 붙여넣으세요.")
        code = input("code: ").strip()
        if "code=" in code:
            code = code.split("code=", 1)[1].split("&", 1)[0]
        tokens = kakao.exchange_code(code)
        print("\n완료. 아래 리프레시 토큰을 KAKAO_REFRESH_TOKEN 으로 저장하세요 (GitHub 모드는 Secret 에):\n")
        print(tokens["refresh_token"])
        return 0

    if args.cmd == "kakao-test":
        from .notify import site_url

        kakao.send_text(kakao.access_token(), "회계사 채용공고 알림 테스트입니다. 이 메시지가 보이면 설정 완료!", site_url())
        print("전송 완료")
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
