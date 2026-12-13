# -*- coding: utf-8 -*-
"""지원사업 레이더 텔레그램 알림 (Actions에서 build_programs.py 다음)
- 새 공고 중 에너지·제조 관련(점수 6 이상, 중소기업 대상)을 한 건씩
- 월요일 07시대 실행에서 주간 요약(이번 주 마감 + 점수 상위)
상태 data/notified.json. 첫 실행은 표시만 하고 요약 1건.
환경변수 TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

KST = timezone(timedelta(hours=9))
SITE = "https://jiwon-radar.pages.dev"
HUB = "https://gov-support-hub-kr.vercel.app/?src=tg_radar"
ALIMI = "https://jiwon-alimi.pages.dev/?src=tg_radar"


def send(tok, chat, text):
    for _ in range(3):
        r = requests.post(f"https://api.telegram.org/bot{tok}/sendMessage", json={"chat_id": chat, "text": text, "disable_web_page_preview": True}, timeout=20)
        if r.status_code == 429:
            time.sleep(min(40, int((r.json().get("parameters") or {}).get("retry_after", 10)) + 1))
            continue
        if not r.ok:
            print("텔레그램 실패", r.status_code, r.text[:200], file=sys.stderr)
        return r.ok
    return False


def md(d):
    if not d:
        return "상시·예산 소진 시"
    dt = datetime.strptime(d, "%Y-%m-%d")
    return f"{dt.month}/{dt.day}({'월화수목금토일'[dt.weekday()]})"


def main():
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "data/programs.json")
    st_path = path.with_name("notified.json")
    tok, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not tok or not chat:
        print("텔레그램 설정 없음", file=sys.stderr)
        return
    items = json.loads(path.read_text(encoding="utf-8"))["items"]
    first = not st_path.exists()
    st = json.loads(st_path.read_text(encoding="utf-8")) if not first else {"notified": [], "weekly": None}
    seen = set(st["notified"])
    now = datetime.now(KST)
    today = now.strftime("%Y-%m-%d")
    sent = 0
    for x in items:
        if x["id"] in seen:
            continue
        seen.add(x["id"])
        if first or x["score"] < 6 or "중소기업" not in (x.get("target") or ""):
            continue
        msg = "\n".join([
            f"[새 지원사업] {x['name']}",
            f"{x.get('org') or ''} · {x.get('region')} · 신청 {md(x.get('start'))}~{md(x.get('end'))}",
            " / ".join(x.get("tags") or []),
            (x.get("summary") or "")[:160],
            f"원문 {x.get('url')}",
            f"전체 목록·지역별 보기 {SITE}",
            f"전 분야 지원사업 모아보기 {HUB}",
        ])
        if send(tok, chat, msg):
            sent += 1
        time.sleep(1.5)
    week = now.strftime("%G-W%V")
    if (first or (now.weekday() == 0 and 6 <= now.hour <= 9)) and st.get("weekly") != week:
        in7 = (now + timedelta(days=7)).strftime("%Y-%m-%d")
        rel = [x for x in items if x["score"] >= 6 and "중소기업" in (x.get("target") or "")]
        soon = sorted([x for x in rel if x.get("end") and today <= x["end"] <= in7], key=lambda x: x["end"])[:10]
        top = [x for x in rel if x not in soon][:8]
        lines = [f"[지원사업 레이더 주간] {md(today)} 에너지·제조 중소기업", f"진행 중 관련 공고 {len(rel)}건", "", f"■ 이번 주 마감 {len(soon)}건"]
        lines += [f"- {x['name']} ({md(x['end'])})" for x in soon] or ["- 없음"]
        lines += ["", "■ 관련도 상위"] + [f"- {x['name']} ({x.get('region')})" for x in top]
        lines += ["", f"지역·분야별로 보기 {SITE}", f"전 분야 정부지원사업 전체 모아보기 {HUB}", f"내 조건 맞춤 공고 매일 아침 무료 알림 {ALIMI}"]
        if send(tok, chat, "\n".join(lines)):
            sent += 1
        st["weekly"] = week
    st["notified"] = sorted(seen)
    st_path.write_text(json.dumps(st, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"텔레그램 {sent}건 (처음 {first})", file=sys.stderr)


if __name__ == "__main__":
    main()