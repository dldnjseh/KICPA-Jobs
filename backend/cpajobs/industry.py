"""공고의 업종 분류.

원문 사이트에 업종 항목이 없는 경우가 많아 회사명·제목의 단어로 판별합니다.
헤드헌팅 공고는 회사명이 서치펌이라 제목의 [코스닥 상장 바이오기업] 같은 설명으로 판별하고,
사람인처럼 업종을 주는 사이트는 그 값을 보조로 씁니다. 맞지 않는 경우가 있으면 아래 규칙에 단어를 추가하세요.
"""
from __future__ import annotations

import re

# (업종, 회사명에서 찾을 패턴, 제목에서 찾을 패턴) — 위에서부터 먼저 맞는 것을 씀
_FIRM_RULES: list[tuple[str, str | None, str | None]] = [
    ("회계법인", r"회계법인|KPMG|딜로이트|Deloitte|PwC|EY한영|^(삼일|안진|한영|삼정)", r"^\[(EY|PwC|딜로이트|삼정)"),
    ("세무법인", r"세무법인|세무회계|세무사무소|회계사무소|택스", None),
    ("금융", r"은행|증권|보험|생명|화재|손해|캐피탈|카드|자산운용|운용|투자|인베스트|신용평가|금융|펀드|파이낸|저축|리츠|벤처스|파트너스$",
     r"자산운용|증권사|은행|보험사|캐피탈|금융사|신용평가|사모펀드|\bPE\b|\bVC\b|벤처캐피탈|생명금융"),
    ("공공기관", r"공사$|공단|진흥원|재단|협회|공제회|^한국.*원$|정부|국세청|금융감독원|감사원", r"공기업|공공기관"),
]
_SECTOR_RULES: list[tuple[str, str]] = [
    ("컨설팅", r"컨설팅\s*펌|컨설팅사|자문사|자문\s*전문|Advisory|딜\s*자문"),
    ("제약·바이오", r"바이오|제약|헬스케어|의료기기|병원"),
    ("IT", r"\bIT\b|플랫폼|소프트웨어|게임|핀테크|테크|AI\s*기업|SaaS"),
    ("에너지", r"에너지|충전|발전|배터리|2차전지|태양광"),
    ("건설·부동산", r"건설|부동산|디벨로퍼|시행사|개발"),
    ("제조", r"제조|자동차|부품|화학|철강|반도체|전자|소재|조선|기계|화장품"),
    ("유통·소비재", r"유통|브랜드|패션|식품|외식|커머스|리테일"),
    ("항공·운송", r"항공|에어|물류|해운|운송"),
    ("교육", r"강사|교육|학원"),
]
_HEADHUNTER_HINT = re.compile(r"헤드헌팅|서치펌|인력|채용대행|아웃소싱")


def classify(company: str, title: str, hint: str = "") -> str:
    company = company or ""
    title = title or ""
    for label, c_pat, t_pat in _FIRM_RULES:
        if (c_pat and re.search(c_pat, company)) or (t_pat and re.search(t_pat, title)):
            return label
    # 제목 앞 [..] 설명(헤드헌팅 공고에서 실제 회사 업종)과 제목 전체, 회사명 순으로 확인
    bracket = " ".join(re.findall(r"\[([^\]]+)\]", title))
    for text in (bracket, title, company):
        for label, pat in _SECTOR_RULES:
            if re.search(pat, text, re.I):
                return label
    if hint and not _HEADHUNTER_HINT.search(hint):
        for label, pat in _SECTOR_RULES:
            if re.search(pat, hint, re.I):
                return label
        return hint
    if re.search(r"컨설팅", company) and not bracket:
        return "컨설팅"
    return "일반기업"
