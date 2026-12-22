# 회계사 채용공고 모음

한국공인회계사회 알림마당(구인 CPA·수습CPA), 사람인, 잡코리아의 **공인회계사 채용공고**를 30분마다 모아
중복을 없애고 **웹사이트 · 안드로이드 앱**으로 보여 주며, 새 공고가 올라오면 **카카오톡(나에게 보내기)** 으로 알려 줍니다.
서버 없이 GitHub(Actions + Pages)만으로 무료로 돌아갑니다.

```
[GitHub Actions, 30분마다]
  수집(backend/cpajobs) → 회계사 공고만 필터 → 중복 제거 → data/jobs.json 저장
        ├─ 새 공고 → 카카오톡 나에게 보내기
        └─ web/ + api/jobs.json → GitHub Pages 배포
[웹사이트]  https://dldnjseh.github.io/KICPA-Jobs/
[안드로이드] 같은 주소의 api/jobs.json 을 읽음
```

## 수집 대상

| 사이트 | 방식 | 비고 |
|---|---|---|
| 한공회 구인(CPA) | 게시판 목록·상세 | robots.txt 전체 허용 |
| 한공회 구인(수습CPA) | 게시판 목록·상세 | |
| 사람인 | 검색 결과 페이지 (공식 API 키가 있으면 API) | `SARAMIN_ACCESS_KEY` Secret 등록 시 공식 API 사용 |
| 잡코리아 | 검색 결과 페이지 | 목록에 마감일이 없어 "원문 확인"으로 표시 |
| 원티드 · 인크루트 · 리멤버 | **제외** | robots.txt 차단 또는 자동접속 차단(2026-11-30 확인) |

일반 구인 사이트 검색 결과에는 "CPA 마케터(광고)"나 "세무회계사무소 사무직" 같은 공고가 섞이므로
`backend/cpajobs/text.py` 의 `is_cpa_job` 규칙으로 걸러냅니다. 같은 공고가 여러 사이트에 올라오면
회사명+제목을 정규화해 하나로 합치고 출처 링크를 모두 보여 줍니다.

## 처음 설정 (한 번만)

### 1. GitHub Pages 켜기
저장소 **Settings → Pages → Build and deployment → Source: GitHub Actions** 로 선택.
그다음 **Actions → collect → Run workflow** 를 한 번 누르면 몇 분 뒤 웹사이트가 열립니다.
(첫 실행은 기존 공고를 등록만 하고 알림은 보내지 않습니다.)

### 2. 카카오톡 알림 (나에게 보내기)
PC에 설치할 것 없이 브라우저만으로 됩니다.

**① GH_PAT 만들기** (리프레시 토큰을 Secret 에 자동 저장·갱신하는 용도)
1. GitHub 오른쪽 위 프로필 → **Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token**
2. Repository access: **Only select repositories → KICPA-Jobs**
3. Permissions → Repository permissions → **Secrets: Read and write**
4. Expiration 은 길게(예: 1년), 생성 후 나오는 `github_pat_...` 값을 복사
5. 저장소 **Settings → Secrets and variables → Actions → New repository secret** 에 이름 `GH_PAT` 로 저장

**② 카카오 앱 만들기**
1. https://developers.kakao.com 로그인 → **내 애플리케이션 → 애플리케이션 추가하기**
2. **REST API 키** 복사 → 저장소 Secret `KAKAO_REST_API_KEY` 로 저장
3. **카카오 로그인** 활성화 ON, **Redirect URI** 에 `https://localhost:3000/oauth` 등록
4. **동의항목**에서 *카카오톡 메시지 전송(talk_message)* 을 사용(선택 동의)으로 설정
5. **플랫폼 → Web** 사이트 도메인에 `https://dldnjseh.github.io` 등록 (메시지 속 링크용)
6. REST API 키 상세 화면의 **클라이언트 시크릿** 값을 Secret `KAKAO_CLIENT_SECRET` 로 저장 (최근 앱은 기본으로 켜져 있어 없으면 KOE010 오류)

**③ 카카오 로그인 → KAKAO_REFRESH_TOKEN 자동 저장**
1. 아래 주소의 `REST_API_KEY` 를 내 키로 바꿔 브라우저에서 열고 로그인·동의
   `https://kauth.kakao.com/oauth/authorize?client_id=REST_API_KEY&redirect_uri=https://localhost:3000/oauth&response_type=code&scope=talk_message`
2. "사이트에 연결할 수 없음" 화면이 나오면 정상입니다. **주소창의 주소 전체를 복사** (`...?code=xxxx`)
3. 10분 안에 저장소 **Actions → kakao-login → Run workflow** 를 누르고 복사한 주소를 붙여넣어 실행
4. 성공하면 `KAKAO_REFRESH_TOKEN` Secret 이 자동으로 만들어지고 카톡 "나와의 채팅"에 테스트 메시지가 옵니다.

리프레시 토큰은 약 2개월 유효하지만 수집 작업이 30분마다 갱신하고 `GH_PAT` 로 새 토큰을 저장하므로 다시 할 필요가 없습니다.
(PC에서 하고 싶으면 `cd backend && KAKAO_REST_API_KEY=... python -m cpajobs kakao-login` 도 됩니다.)

### 3. 안드로이드 앱
`android/` 가 바뀌면 **Actions → android** 가 APK 를 만들어 **Releases → android-latest** 에 올립니다.
휴대폰에서 `cpa-jobs.apk` 를 내려받아 설치하세요(출처를 알 수 없는 앱 허용 필요).
앱은 `https://dldnjseh.github.io/KICPA-Jobs/api/jobs.json` 을 읽습니다. 직접 빌드할 때는 Android Studio 로 `android/` 를 열고
`android/gradle.properties` 의 `cpajobsApiBaseUrl` 을 바꾸면 됩니다.

## 로컬에서 실행해 보기

```bash
cd backend
pip install -r requirements.txt
python -m cpajobs run --out ../web --no-notify   # 수집 1회, web/api/jobs.json 생성
python -m cpajobs serve                          # http://localhost:8000 (웹+API, 30분마다 수집)
python -m pytest                                 # 오프라인 테스트
```

## API

`GET /api/jobs.json` (GitHub Pages 에서는 정적 파일, 서버 모드에서는 FastAPI)

```json
{
  "updated_at": "2026-11-30T06:00:00+00:00",
  "count": 99,
  "sources": {"kicpa_cpa": "한공회 구인(CPA)", "saramin": "사람인", ...},
  "jobs": [{
    "id": "3f2a...", "title": "...", "company": "...", "location": "서울 강남구",
    "career": "3~5년", "employment": "Full Time", "deadline": "2026-12-31",
    "posted_at": "2026-11-30", "first_seen": "2026-11-30T05:50:00+00:00",
    "links": [{"source": "kicpa_cpa", "url": "https://www.kicpa.or.kr/..."}]
  }]
}
```
서버 모드에는 검색용 `GET /api/jobs?q=삼일&source=saramin` 도 있습니다.

## 노출·알림 조건
- **제외**: 한공회 구인(수습CPA) 게시판, 제목에 '수습'이 들어간 공고, 최소 요구 경력이 **5년 미만**인 공고(신입 포함)
- 제목에 **파트너·개업·독립채산** 등이 들어간 영입 공고도 제외합니다.
- 한공회 공고는 **등록일로부터 만 7일**이 지나면 제외합니다 (`KICPA_MAX_AGE_DAYS`, 0 이면 끔).
- 경력 '무관'이고 제목에도 연차가 없는 일반 공고는 판단할 수 없어 보여 줍니다.
- 조건은 `backend/cpajobs/filters.py`, 또는 워크플로 환경변수 `MIN_CAREER_YEARS`(0이면 끔)·`EXCLUDE_SOURCES` 로 바꿀 수 있습니다.
- 조건에 안 맞는 공고도 내부적으로는 저장해 두므로, 조건을 바꾸면 다음 수집 때 바로 반영됩니다.

## 카카오톡 알림 시각
수집은 30분마다 하고, 알림은 **매일 오후 5시(KST) 이후 첫 수집 때** 그날 새로 올라온 공고를 목록으로 한 번에 보냅니다.
카톡 한 메시지는 200자 제한이 있어 공고가 많으면 여러 메시지로 나뉘며(최대 10개), "전체 보기"를 누르면 사이트의 새 공고 목록이 열립니다.
새 공고가 없는 날은 보내지 않습니다. 시각은 `DIGEST_HOUR`, 즉시 알림으로 되돌리려면 `NOTIFY_MODE=instant`.

## 운영 메모
- 각 사이트 요청 사이 1.5초 간격, 공고 수집은 30분마다. 사이트 구조가 바뀌어 한 곳이 실패해도 나머지는 계속 수집합니다(Actions 로그에 오류 표시).
- 마감일이 지났거나 3일 동안 목록에서 사라진 공고는 자동으로 내립니다.
- 새 사이트 추가: `backend/cpajobs/sources/` 에 `collect(known_ids) -> list[RawJob]` 를 만들고 `sources/__init__.py` 에 등록.
