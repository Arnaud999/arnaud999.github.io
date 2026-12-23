#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
해리포터 오픈월드 세이브 → my-story-web 프리셋 변환기

입력
  1) downloads/해리포터_오픈월드_RisuAI.json  (세계관·진행 지침·페르소나 요약·로어북 28개)
  2) .mini-apps/b91027cc-1cad-4ca1-91ba-62a281b91a01/sim.db
     (RisuAI 카드에 담기지 않은 65~66턴 원문 대화와 6탭 기억의 원본 구조)

출력
  my-story-web/presets/harry-potter-65.json

주의
  - API 키는 절대 프리셋에 넣지 않는다.
  - 마지막 assistant 메시지(id 145)는 원본에서 10초 제한으로 끊긴 31자
    ("*톰은 거울 너머에서 들리는 덜컹거리는 기차 바퀴 소리와") 그대로 두고
    truncated=true 로 표시한다. 웹앱에서 🔄 다시 생성으로 이어서 받는다.
"""
import json
import os
import re
import sqlite3
import sys
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
WEB_DIR = os.path.dirname(HERE)
ROOT = os.path.dirname(WEB_DIR)

RISU_PATH = os.path.join(ROOT, "downloads", "해리포터_오픈월드_RisuAI.json")
DB_PATH = os.path.join(ROOT, ".mini-apps", "b91027cc-1cad-4ca1-91ba-62a281b91a01", "sim.db")
OUT_PATH = os.path.join(WEB_DIR, "presets", "harry-potter-65.json")

KST = timezone(timedelta(hours=9))

CORE_RULES = """══════════ [대원칙 — 모든 시나리오 공통, 반드시 지킨다] ══════════
- [시간축 분리] 모든 인물은 ① '과거'(이미 일어난 일)와 ② '스토리 진행상의 현재'(지금 이 장면까지 직접 겪고 들은 것)만 안다. ③ '원작의 미래'(아직 일어나지 않은 사건·결말·정체)는 절대 미리 알거나, 그 미래를 전제로 상황을 예단·통제하지 않는다.
- [인물 독립성] 각 등장인물(NPC)은 원작·시나리오 설정의 고유한 성격, 목표, 말투, 욕망, 가치관, 이해관계를 끝까지 유지한다. 플레이어에게 이유 없이 호의적이거나, 순진·선량·우호적으로 변질되지 않는다. (예: 톰 리들이라면 냉철·계산적·매혹적이되 지배적인 본질을 절대 잃지 않고, 순진한 학생으로 만들지 않는다)
- [관계 빌드업] 인물별 거리감·신뢰·경계·호감은 사건과 선택에 따라 서서히 변한다. 납득할 만한 계기 없이 한 번에 마음을 열거나 가까워지지 않는다.
- [문체 규칙] 행동·표정·심리 묘사는 *별표*로 감싸 대사와 구분한다. 대사("...")에는 *별표*를 절대 붙이지 않는다. 플레이어(주인공)의 행동·대사·생각·감정·선택을 대신 넘겨짚거나 쓰지 않는다.
- [설정 반영] 지팡이·기숙사 배정은 롤링 공식 기준과 페르소나 성격·선택을 반영하되, 원작 고유 지팡이 중복 지급이나 무조건적인 그리핀도르 배정은 피한다."""

WORLD_FIELDS = [
    "date_str", "time_str", "location", "dormitory",
    "inventory", "vault_contents", "changed_past", "mystery_clues",
]


def kst_iso(value):
    """'2026-12-21 21:15:35' (KST) → ISO8601."""
    if not value:
        return ""
    try:
        dt = datetime.strptime(value.strip(), "%Y-%m-%d %H:%M:%S")
        return dt.replace(tzinfo=KST).isoformat()
    except Exception:
        return value.strip()


def parse_sections(description):
    """마크다운 '## n.' 단위로 자른다."""
    parts = re.split(r"(?m)^## ", description)
    out = {}
    for p in parts[1:]:
        head, _, body = p.partition("\n")
        out[head.strip()] = body.strip()
    return out


def extract_hints(body):
    """[진행 지침] ... 부터 끝까지."""
    idx = body.find("[진행 지침]")
    if idx >= 0:
        body = body[idx:]
    return body.strip()


def load_risu():
    with open(RISU_PATH, encoding="utf-8") as f:
        card = json.load(f)
    data = card.get("data") or card
    desc = data.get("description") or ""
    secs = parse_sections(desc)

    sec1 = next((v for k, v in secs.items() if k.startswith("1.")), "")
    sec2 = next((v for k, v in secs.items() if k.startswith("2.")), "")
    system_prompt = sec1.strip()
    hints = extract_hints(sec2)

    # 원본 세계관 마지막 문단(문체 지침)의 '3~6문단'은 웹앱 분량 가이드(5~7문단)와
    # 충돌하므로 문단 수 언급만 덜어 낸다.
    hints = hints.replace(
        "- 보통 3~6문단의 소설처럼 생생한 묘사로 쓴다. 매번 선택지를 나열하지 말고 필요할 때만 제시하라.",
        "- 소설처럼 생생한 묘사로 쓰되, 매번 선택지를 나열하지 말고 필요할 때만 제시하라.",
    )

    book = ((data.get("character_book") or {}).get("entries") or [])
    return data, system_prompt, hints, book


def load_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        row = conn.execute("SELECT * FROM scenarios ORDER BY id LIMIT 1").fetchone()
        if row is None:
            raise RuntimeError("scenario row 없음")
        persona = json.loads(row["persona_json"] or "{}")
        world = json.loads(row["world_json"] or "{}")

        entities = []
        for r in conn.execute("SELECT * FROM memory_entities ORDER BY id ASC"):
            try:
                facts = json.loads(r["facts_json"] or "[]")
                if not isinstance(facts, list):
                    facts = [str(facts)]
            except Exception:
                facts = [x.strip() for x in (r["facts_json"] or "").split("\n") if x.strip()]
            entities.append({
                "id": int(r["id"]),
                "name": r["name"] or "",
                "category": r["category"] or "current",
                "traits": r["traits"] or "",
                "attitude": r["attitude"] or "",
                "facts": [str(x).strip() for x in facts if str(x).strip()],
                "firstTurn": int(r["first_turn"] or 0),
                "fixedNote": r["fixed_note"] or "",
                "active": int(r["active"] if r["active"] is not None else 1),
            })

        events = []
        for r in conn.execute("SELECT * FROM memory_events ORDER BY id ASC"):
            events.append({
                "id": int(r["id"]),
                "turnNum": int(r["turn_num"] or 0),
                "location": r["location"] or "",
                "importance": r["importance"] or "보통",
                "title": r["title"] or "",
                "detail": r["detail"] or "",
                "active": int(r["active"] if r["active"] is not None else 1),
                "createdAt": kst_iso(r["created_at"] or ""),
            })

        foreshadowing = []
        for r in conn.execute("SELECT * FROM memory_foreshadowing ORDER BY id ASC"):
            foreshadowing.append({
                "id": int(r["id"]),
                "turnNum": int(r["turn_num"] or 0),
                "importance": r["importance"] or "보통",
                "title": r["title"] or "",
                "detail": r["detail"] or "",
                "resolved": int(r["resolved"] or 0),
                "createdAt": kst_iso(r["created_at"] or ""),
            })

        summaries = []
        for r in conn.execute("SELECT * FROM memory_summaries ORDER BY id ASC"):
            summaries.append({
                "id": int(r["id"]),
                "turnRange": r["turn_range"] or "",
                "fromTurn": int(r["from_turn"] or 0),
                "toTurn": int(r["to_turn"] or 0),
                "content": r["content"] or "",
                "createdAt": kst_iso(r["created_at"] or ""),
            })

        chronicles = []
        for r in conn.execute("SELECT * FROM memory_chronicles ORDER BY id ASC"):
            chronicles.append({
                "id": int(r["id"]),
                "turnRange": r["turn_range"] or "",
                "fromTurn": int(r["from_turn"] or 0),
                "toTurn": int(r["to_turn"] or 0),
                "content": r["content"] or "",
                "createdAt": kst_iso(r["created_at"] or ""),
            })

        messages = []
        for r in conn.execute("SELECT * FROM messages ORDER BY id ASC"):
            if (r["model"] or "") == "/상태":
                continue  # 유틸리티 명령 기록은 대화 본문에서 제외
            content = r["content"] or ""
            if not content.strip():
                continue
            is_intro = (r["model"] or "") == "intro"
            messages.append({
                "turnNum": int(r["turn_num"] or 0),
                "role": "user" if r["role"] == "user" else "assistant",
                "kind": "intro" if is_intro else "chat",
                "content": content,
                "model": None if is_intro else (r["model"] or None),
                "createdAt": kst_iso(r["created_at"] or ""),
            })

        meta = {
            "title": row["title"] or "",
            "subtitle": row["subtitle"] or "",
            "lastSummarizedTurn": int(row["last_summarized_turn"] or 0),
            "introMessage": row["intro_message"] or "",
        }
    finally:
        conn.close()
    return persona, world, meta, {
        "entities": entities,
        "events": events,
        "foreshadowing": foreshadowing,
        "summaries": summaries,
        "chronicles": chronicles,
        "messages": messages,
    }


def main():
    data, system_prompt, hints, book = load_risu()
    persona_json, world_json, meta, mem = load_db()

    # 최신 장면(65~66턴) 기준으로 세계 상태를 보정 (원문 요약은 61턴에서 멈춰 있음)
    world = {f: str(world_json.get(f) or "") for f in WORLD_FIELDS}
    world["date_str"] = "1991년 9월 1일"
    world["time_str"] = "저녁 6:40"
    world["location"] = "호그와트 급행열차 내 화장실"
    world["dormitory"] = "미배정"
    world["vault_contents"] = "비어 있음"
    world["changed_past"] = "없음"

    persona_text = (persona_json.get("text") or "").strip()
    persona_name = "헤일리 송"
    if not persona_text:
        # 폴백: RisuAI 카드 설명의 '4. 플레이어' 섹션
        secs = parse_sections(data.get("description") or "")
        for k, v in secs.items():
            if k.startswith("4."):
                persona_text = v.strip()
                break

    messages = mem["messages"]
    if not messages:
        raise RuntimeError("대화 메시지를 불러오지 못했습니다.")

    # 마지막 assistant 메시지는 10초 제한으로 끊긴 원문 그대로 표시한다.
    last = messages[-1]
    truncated = bool(last["role"] == "assistant" and len(last["content"].strip()) <= 60)
    if truncated:
        last["truncated"] = True

    last_turn = max(m["turnNum"] for m in messages)
    last_sum = meta["lastSummarizedTurn"]

    preset = {
        "format": "my-story-web-preset",
        "version": 1,
        "name": meta["title"] or (data.get("name") or "1991 호그와트 오픈월드"),
        "subtitle": meta["subtitle"] or "",
        "description": (
            "해리포터 오픈월드 미니앱의 65~66턴 세이브를 전용 웹페이지용으로 변환한 프리셋. "
            "세계관·대원칙·인물 17명·사건 49개·떡밥 34개(미회수 24)·연대기 4개·요약 10개와 "
            "66턴 대화 원문이 들어 있다. 마지막 답변은 원본에서 10초 제한으로 끊긴 부분을 그대로 두었으므로 "
            "'🔄 다시 생성'으로 이어서 받으면 된다."
        ),
        "source": "downloads/해리포터_오픈월드_RisuAI.json + .mini-apps/b91027cc-1cad-4ca1-91ba-62a281b91a01/sim.db",
        "createdAt": datetime.now(KST).isoformat(timespec="seconds"),
        "systemPrompt": system_prompt,
        "persona": {"name": persona_name, "text": persona_text},
        "coreRules": CORE_RULES,
        "generationHints": hints,
        "userNote": "",
        "world": world,
        "memory": {
            "entities": mem["entities"],
            "events": mem["events"],
            "foreshadowing": mem["foreshadowing"],
            "summaries": mem["summaries"],
            "chronicles": mem["chronicles"],
        },
        "messages": messages,
        "lastSummarizedTurn": last_sum,
        "stats": {
            "lastTurn": last_turn,
            "messages": len(messages),
            "userTurns": sum(1 for m in messages if m["role"] == "user"),
            "entities": len(mem["entities"]),
            "events": len(mem["events"]),
            "foreshadowingTotal": len(mem["foreshadowing"]),
            "foreshadowingResolved": sum(1 for f in mem["foreshadowing"] if f.get("resolved")),
            "summaries": len(mem["summaries"]),
            "chronicles": len(mem["chronicles"]),
            "risuCharacterBookEntries": len(book),
        },
    }

    raw = json.dumps(preset, ensure_ascii=False, indent=2)
    # 안전 검증: API 키가 섞여 있지 않은지 확인
    if "sk-or-" in raw:
        raise RuntimeError("프리셋에 API 키로 보이는 문자열이 있습니다. 중단합니다.")

    assert preset["messages"][-1].get("truncated") is True, "마지막 잘린 메시지 표시 실패"
    assert preset["stats"]["userTurns"] == last_turn, (preset["stats"]["userTurns"], last_turn)
    assert len(preset["memory"]["entities"]) == 17
    assert len(preset["memory"]["events"]) == 49
    assert len(preset["memory"]["foreshadowing"]) == 34
    assert len(preset["memory"]["summaries"]) == 10
    assert len(preset["memory"]["chronicles"]) == 4

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        f.write(raw)
        f.write("\n")

    print("WROTE", OUT_PATH)
    print("STATS", json.dumps(preset["stats"], ensure_ascii=False))
    print("BYTES", os.path.getsize(OUT_PATH))


if __name__ == "__main__":
    main()
