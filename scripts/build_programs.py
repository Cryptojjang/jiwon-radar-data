# -*- coding: utf-8 -*-
"""지원사업 레이더 - 기업마당 지원사업정보 API → data/programs.json (2026-12-06)

에너지·제조 중소기업 관점 태그와 점수를 붙인다. 개인정보는 다루지 않는다.
환경변수 BIZINFO_KEY (기업마당 인증키). 사용: python scripts/build_programs.py [출력경로]
"""
from __future__ import annotations

import html
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

KST = timezone(timedelta(hours=9))
API = "https://www.bizinfo.go.kr/uss/rss/bizinfoApi.do"
REGIONS = ["서울", "부산", "대구", "인천", "광주", "대전", "울산", "세종", "경기", "강원", "충북", "충남", "전북", "전남", "경북", "경남", "제주"]
TAGS = [
    ("에너지·탄소", r"에너지|탄소|온실가스|배출권|넷제로|탄소중립|효율|고효율|절감|RE100|ESG|녹색|친환경|기후"),
    ("수소·신재생", r"수소|연료전지|태양광|풍력|재생에너지|신재생|ESS|이차전지|배터리|전기차|충전"),
    ("제조·스마트공장", r"제조|스마트공장|스마트 ?제조|공정|설비|자동화|뿌리|소부장|소재|부품|장비|금형|로봇"),
    ("R&D·기술개발", r"R&D|연구개발|기술개발|기술사업화|실증|시제품|특허|인증|시험|평가"),
    ("수출·해외", r"수출|해외|글로벌|바이어|무역|전시회|박람회|현지"),
    ("자금·융자", r"융자|정책자금|보증|대출|이차보전|투자"),
    ("인력·채용", r"채용|인력|일자리|고용|인건비|교육훈련"),
]
SMALL_ONLY = re.compile(r"^(소상공인|예비창업자|청년|개인|전통시장)")


def clean(s: str | None, n: int = 320) -> str:
    t = re.sub(r"<[^>]+>", " ", html.unescape(s or ""))
    t = re.sub(r"\s+", " ", t).strip()
    return t[:n]


def region_of(it: dict) -> str:
    text = f"{it.get('pblancNm', '')} {it.get('hashtags', '')}"
    m = re.match(r"\[([^\]]+)\]", it.get("pblancNm") or "")
    head = m.group(1) if m else ""
    found = [r for r in REGIONS if r in head] or [r for r in REGIONS if r in (it.get("hashtags") or "").split(",")]
    if "전남광주" in text and not found:
        found = ["전남", "광주"]
    if not found or len(found) >= 10:
        return "전국"
    return ",".join(found)


def period(s: str | None) -> tuple[str | None, str | None]:
    ds = re.findall(r"(20\d\d)[-.]?(\d\d)[-.]?(\d\d)", s or "")
    ds = [f"{a}-{b}-{c}" for a, b, c in ds]
    if not ds:
        return None, None
    return ds[0], ds[-1] if len(ds) > 1 else None


def fetch_rows(key: str, tries: int = 3) -> list:
    last: Exception | None = None
    for i in range(tries):
        try:
            r = requests.get(API, params={"crtfcKey": key, "dataType": "json", "searchCnt": "0"}, timeout=(20, 90))
            r.raise_for_status()
            return r.json().get("jsonArray") or []
        except Exception as e:  # noqa: BLE001
            last = e
            print(f"기업마당 접속 재시도 {i + 1}/{tries}: {type(e).__name__}", file=sys.stderr)
            time.sleep(20 * (i + 1))
    raise last  # type: ignore[misc]


def recent_enough(path: Path, hours: int = 36) -> bool:
    """기존 자료가 36시간 안에 갱신됐으면 이번 실패는 넘긴다. 더 오래되면 실패로 알린다. (2026-12-14)"""
    try:
        t = datetime.strptime(json.loads(path.read_text(encoding="utf-8"))["updatedAt"], "%Y-%m-%d %H:%M").replace(tzinfo=KST)
        return datetime.now(KST) - t < timedelta(hours=hours)
    except Exception:  # noqa: BLE001
        return False


def main() -> None:
    key = os.environ.get("BIZINFO_KEY")
    if not key:
        sys.exit("BIZINFO_KEY 없음")
    out_path = Path(sys.argv[1] if len(sys.argv) > 1 else "data/programs.json")
    try:
        rows = fetch_rows(key)
    except Exception as e:  # 기업마당이 잠깐 안 열릴 때
        if recent_enough(out_path):
            print(f"::warning::기업마당 접속 실패, 기존 자료 유지 ({type(e).__name__})")
            return
        raise
    today = datetime.now(KST).strftime("%Y-%m-%d")
    out = []
    for it in rows:
        name = it.get("pblancNm") or ""
        summary = clean(it.get("bsnsSumryCn"))
        text = f"{name} {summary} {it.get('hashtags', '')} {it.get('pldirSportRealmMlsfcCodeNm', '')}"
        tags = [t for t, rx in TAGS if re.search(rx, text, re.I)]
        start, end = period(it.get("reqstBeginEndDe"))
        target = it.get("trgetNm") or ""
        if end and end < today:
            continue
        score = 0.0
        score += 3 if "에너지·탄소" in tags else 0
        score += 3 if "수소·신재생" in tags else 0
        score += 2 if "제조·스마트공장" in tags else 0
        score += 1.5 if "R&D·기술개발" in tags else 0
        score += 1 if "수출·해외" in tags else 0
        score += 1 if "중소기업" in target else 0
        if SMALL_ONLY.match(target) and "중소기업" not in target:
            score -= 3
        out.append({
            "id": it.get("pblancId"), "name": name, "org": it.get("jrsdInsttNm"), "agency": it.get("excInsttNm"),
            "field": it.get("pldirSportRealmLclasCodeNm"), "sub": it.get("pldirSportRealmMlsfcCodeNm"), "target": target,
            "region": region_of(it), "start": start, "end": end, "period": it.get("reqstBeginEndDe"),
            "url": it.get("pblancUrl"), "summary": summary, "how": clean(it.get("reqstMthPapersCn"), 160), "contact": clean(it.get("refrncNm"), 80),
            "views": it.get("inqireCo"), "created": (it.get("creatPnttm") or "")[:10], "tags": tags, "score": round(score, 1),
        })
    out.sort(key=lambda x: (-x["score"], x["end"] or "9999"))
    data = {"updatedAt": datetime.now(KST).strftime("%Y-%m-%d %H:%M"), "source": "기업마당(bizinfo.go.kr) 지원사업정보 API", "count": len(out), "items": out}
    path = out_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    energy = sum(1 for x in out if x["score"] >= 3)
    print(f"진행 중 {len(out)}건, 에너지·제조 관련(점수 3+) {energy}건", file=sys.stderr)


if __name__ == "__main__":
    main()