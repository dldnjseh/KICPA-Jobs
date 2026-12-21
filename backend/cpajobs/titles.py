"""표에 보여 줄 공고 제목 정리: 회계법인 공고의 제목에서 회계법인 이름을 뺌 (회사 열에 이미 있으므로).

예) "[삼정KPMG] Tax 3 본부 경력직 회계사 채용" → "Tax 3 본부 경력직 회계사 채용"
    "[대주회계법인 5사업부] 경력회계사 채용 공고" → "[5사업부] 경력회계사 채용 공고"
원래 제목은 저장 데이터와 중복 판별에 그대로 씁니다.
"""
from __future__ import annotations

import re

_BRANDS = r"삼정\s*KPMG|KPMG|딜로이트|Deloitte|EY\s*한영|EY|PwC|Forvis\s*Mazars|PKF|BDO|ACM|Crowe|RSM|Grant\s*Thornton|Nexia|Moore|Baker\s*Tilly|HLB"
# 괄호 안에서만 쓰는 일반 패턴 (예: [OO회계법인 대구지점])
_GENERIC = r"[가-힣A-Za-z]{1,10}\s?회계법인(?:\s?[가-힣]{1,6}(?:지사|지점|분실))?"


def _core(company: str) -> str:
    c = re.sub(r"\s+\S*(지사|지점|분실)$", "", company.strip())
    c = re.sub(r"회계법인|\(주\)|㈜|유한회사|주식회사", "", c)
    return re.sub(r"\s+", "", c)


def clean_title(title: str, company: str) -> str:
    if "회계법인" not in company and not re.search(_BRANDS, company):
        return title
    core = _core(company)
    pats = [_BRANDS]
    if len(core) >= 2:
        spaced = r"\s?".join(map(re.escape, core))
        pats.insert(0, rf"회계법인\s?{spaced}")
        pats.insert(0, rf"(?:(?:{_BRANDS})\s*)?{spaced}(?:\s?회계법인)?(?:\s?[가-힣]{{1,6}}(?:지사|지점|분실))?")
    name = re.compile("|".join(f"(?:{p})" for p in pats), re.I)
    name_in_bracket = re.compile("|".join(f"(?:{p})" for p in pats + [_GENERIC]), re.I)

    def in_bracket(m: re.Match) -> str:
        inner = name_in_bracket.sub(" ", m.group(2)).strip(" ,·-/")
        return f"{m.group(1)}{inner}{m.group(3)}" if inner else " "

    t = re.sub(r"([\[(【<])([^\[\]()【】<>]*)([\])】>])", in_bracket, title)
    t = name.sub(" ", t)
    t = re.sub(r"(^|\s)(에서|,|·|-|/|:)(?=\s)", " ", t)
    t = re.sub(r"([\[(【])\s+", r"\1", t)
    t = re.sub(r"\s{2,}", " ", t).strip(" ,·-/:")
    if t.startswith("[") and t.endswith("]") and t.count("[") == 1:
        t = t[1:-1].strip()
    return t if len(t) >= 4 else title
