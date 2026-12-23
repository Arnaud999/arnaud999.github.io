#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
my-story-web 정적 검증 스크립트
- QuickJS로 app.js 구문 + 핵심 순수 함수 단위 테스트
- 프리셋 JSON 유효성/카운트/민감정보 검사
- HTML/CSS 필수 요구사항 검사
"""
import json
import os
import re
import sys

import quickjs

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.dirname(HERE)

APP_JS = os.path.join(WEB, "app.js")
INDEX_HTML = os.path.join(WEB, "index.html")
STYLE_CSS = os.path.join(WEB, "style.css")
MANIFEST = os.path.join(WEB, "manifest.json")
PRESET = os.path.join(WEB, "presets", "harry-potter-65.json")

failures = []


def check(name, cond, detail=""):
    if cond:
        print("  PASS  " + name)
    else:
        print("  FAIL  " + name + (" — " + detail if detail else ""))
        failures.append(name)


def section(t):
    print("\n== " + t + " ==")


def main():
    app_src = open(APP_JS, encoding="utf-8").read()
    html = open(INDEX_HTML, encoding="utf-8").read()
    css = open(STYLE_CSS, encoding="utf-8").read()
    manifest = json.load(open(MANIFEST, encoding="utf-8"))
    preset = json.load(open(PRESET, encoding="utf-8"))

    # ------------------------------------------------------------------
    section("1. 파일 존재")
    for path in [APP_JS, INDEX_HTML, STYLE_CSS, MANIFEST, PRESET,
                 os.path.join(WEB, "icons", "apple-touch-icon.png"),
                 os.path.join(WEB, "icons", "icon-192.png"),
                 os.path.join(WEB, "icons", "icon-512.png"),
                 os.path.join(WEB, "icons", "icon-maskable-512.png")]:
        check("exists: " + os.path.relpath(path, WEB), os.path.isfile(path))

    # ------------------------------------------------------------------
    section("2. QuickJS 구문 검사")
    ctx = quickjs.Context()
    try:
        ctx.eval(app_src)
        check("app.js parses & loads in QuickJS", True)
    except Exception as e:  # noqa
        check("app.js parses & loads in QuickJS", False, str(e))
        print("\n치명적 구문 오류 — 중단")
        sys.exit(1)
    check("__StoryWeb test API exported", ctx.eval("typeof globalThis.__StoryWeb === 'object'") is True)

    def js(expr):
        return ctx.eval(expr)

    def jsjson(expr):
        return json.loads(ctx.eval("JSON.stringify(" + expr + ")"))

    # ------------------------------------------------------------------
    section("3. 순수 함수 단위 테스트")
    check("esc escapes < > & \" '",
          js("__StoryWeb.esc('<script>\"a&b\"</script>')") == '&lt;script&gt;&quot;a&amp;b&quot;&lt;/script&gt;')
    check("extractJson removes code fence",
          jsjson("__StoryWeb.extractJson('```json\\n{\"a\": 1}\\n```')") == {"a": 1})
    check("extractJson extracts object from chatter",
          jsjson("__StoryWeb.extractJson('앞말 {\"ok\": true, \"n\": [1,2]} 뒷말')") == {"ok": True, "n": [1, 2]})
    sugg = jsjson("__StoryWeb.parseSuggestions('{\"suggestions\": [\"대답1\", \"대답2\", \"대답3\"]}')")
    check("parseSuggestions JSON", sugg == ["대답1", "대답2", "대답3"], str(sugg))
    fallback = jsjson("__StoryWeb.parseSuggestions('1. 첫 번째\\n2. 두 번째\\n3. 세 번째')")
    check("parseSuggestions numbered fallback", fallback == ["첫 번째", "두 번째", "세 번째"], str(fallback))
    alt = jsjson("__StoryWeb.normalizeAlternation([{role:'user',content:'a'},{role:'user',content:'b'},{role:'assistant',content:'c'}])")
    check("normalizeAlternation merges same-role",
          alt == [{"role": "user", "content": "a\n\nb"}, {"role": "assistant", "content": "c"}], str(alt))
    kws = jsjson("__StoryWeb.extractKeywords('회중시계가 진동했고 톰 리들이 말했다', ['톰 리들'])")
    check("extractKeywords strips Korean particle (회중시계)", "회중시계" in kws, str(kws))
    check("extractKeywords finds extra name (톰 리들)", "톰 리들" in kws, str(kws))

    # 서술 렌더링
    out = js("__StoryWeb.renderNarrative('1991년 9월 1일 · 저녁 6:40 · 호그와트 급행열차\\n\\n*덜컹거리는 소리.* 그가 말했다. \"이제야 받네.\" <script>alert(1)</script>')")
    check("renderNarrative scene-head", 'class="scene-head"' in out and "1991년 9월 1일" in out, out[:200])
    check("renderNarrative *...* → em.action", '<em class="action">덜컹거리는 소리.</em>' in out, out)
    check("renderNarrative quote → span.dialogue", '<span class="dialogue">&quot;이제야 받네.&quot;</span>' in out, out)
    check("renderNarrative escapes raw HTML", "<script>alert(1)</script>" not in out and "&lt;script&gt;" in out, out)

    out_u = js("__StoryWeb.renderNarrative('*톰은 거울 너머에서 들리는 덜컹거리는 기차 바퀴 소리와')")
    check("unclosed leading asterisk renders as em.action without literal *",
          out_u == '<p><em class="action">톰은 거울 너머에서 들리는 덜컹거리는 기차 바퀴 소리와</em></p>', out_u)

    out2 = js("__StoryWeb.renderNarrative('*“이제야 받네. 몇 번이나 불렀는데 어디서 뭘 하고 있던 거야?”*')")
    check("dialogue wrapped inside asterisks renders as bright dialogue, not italic",
          '<span class="dialogue">“이제야 받네. 몇 번이나 불렀는데 어디서 뭘 하고 있던 거야?”</span>' in out2
          and '<em class="action">“' not in out2, out2)

    out3 = js("__StoryWeb.renderNarrative('여기 **미세하게** 진동했다')")
    check("**bold** renders as <strong>", "<strong>미세하게</strong>" in out3, out3)

    # ------------------------------------------------------------------
    section("4. 프리셋 주입 후 프롬프트 · 기억 소환 · payload 테스트")
    ctx.eval("var __PRESET__ = " + json.dumps(preset, ensure_ascii=False) + ";")
    sys_prompt = ctx.eval(
        "__StoryWeb.buildSystemPrompt(__PRESET__, "
        "{lengthGuideOn:true, lengthGuideText: __StoryWeb.DEFAULT_LENGTH_GUIDE}, "
        "__PRESET__.memory, null, __PRESET__.messages[0].content)"
    )
    for token in [
        "[시간축 분리]", "[인물 독립성]", "[문체 규칙]",
        "대사(\"...\")에는 *별표*를 절대 붙이지 않는다", "주인공)의 행동·대사·생각·감정·선택을 대신 넘겨짚거나 쓰지 않는다",
        "해리포터 오픈월드 시뮬레이터", "1991년 9월 1일", "저녁 6:40", "호그와트 급행열차 내 화장실",
        "헤일리 송", "연대기", "최근 기억 요약", "주요 인물·개체 기억", "미회수 떡밥", "최근 사건 기록",
        "첫 장면 — 인트로", "[분량 지침]", "5~7문단 이내", "톰 리들"
    ]:
        check("buildSystemPrompt contains: " + token, token in sys_prompt)

    sys_prompt_no_lg = ctx.eval(
        "__StoryWeb.buildSystemPrompt(__PRESET__, {lengthGuideOn:false, lengthGuideText:'X'}, __PRESET__.memory, null, '')"
    )
    check("lengthGuideOn:false removes [분량 지침]", "[분량 지침]" not in sys_prompt_no_lg)

    rel = jsjson("__StoryWeb.retrieveRelevant('회중시계를 꺼내고 톰 리들을 조심스럽게 불렀다', __PRESET__.memory, 66, {})")
    check("retrieveRelevant returns events", len(rel["events"]) > 0, str(len(rel["events"])))
    check("retrieveRelevant returns entities incl. 톰 리들",
          any(e["name"] == "톰 리들 (과거의 편린)" for e in rel["entities"]), str([e["name"] for e in rel["entities"]]))
    check("retrieveRelevant returns foreshadowing", len(rel["foreshadowing"]) > 0, str(len(rel["foreshadowing"])))

    sys_with_rel = ctx.eval(
        "var __rel__ = __StoryWeb.retrieveRelevant('회중시계를 꺼내고 톰 리들을 불렀다', __PRESET__.memory, 66, {});"
        "__StoryWeb.buildSystemPrompt(__PRESET__, {}, __PRESET__.memory, __rel__, '')"
    )
    check("buildSystemPrompt includes 관련 기억 소환 block", "관련 기억 소환" in sys_with_rel)

    status = ctx.eval("__StoryWeb.buildStatusReport(__PRESET__, __PRESET__.memory)")
    check("buildStatusReport includes date & mirror relation",
          "1991년 9월 1일" in status and "거울 연결" in status and "톰 리들" in status, status[:300])

    p1 = jsjson("__StoryWeb.buildPayload('google/gemini-3.8-flash', [{role:'user',content:'hi'}], {stream:true})")
    check("payload gemini-3.8 default reasoning minimal + exclude true",
          p1["reasoning"]["effort"] == "minimal" and p1["reasoning"]["exclude"] is True, str(p1.get("reasoning")))
    check("payload stream:true + usage.include", p1["stream"] is True and p1.get("usage", {}).get("include") is True)
    check("payload default temp 1.0 & max_tokens 2200",
          p1["temperature"] == 1.0 and p1["max_tokens"] == 2200, str((p1["temperature"], p1["max_tokens"])))
    p2 = jsjson("__StoryWeb.buildPayload('google/gemini-4-hydrogen', [], {})")
    check("payload gemini-4 → minimal", p2["reasoning"]["effort"] == "minimal")
    p3 = jsjson("__StoryWeb.buildPayload('deepseek/deepseek-v4-flash', [], {})")
    check("payload deepseek → none", p3["reasoning"]["effort"] == "none")
    p4 = jsjson("__StoryWeb.buildPayload('anthropic/claude-sonnet-5', [], {reasoningMode:'low', reasoningExclude:false})")
    check("payload manual reasoning low + exclude false",
          p4["reasoning"]["effort"] == "low" and p4["reasoning"]["exclude"] is False)

    labels = jsjson("__StoryWeb.MODELS.map(function(m){return m.label;}).concat(['__CUSTOM__'])")
    for want in ["플래시 3.8", "플래시 3", "하이드로젠 4", "프로 2.5", "프로 3.1", "클로드 소넷 5", "딥시크 V4 플래시", "플래시 2.5 라이트"]:
        check("model list contains: " + want, want in labels, str(labels))
    check("custom model option exists", "CUSTOM_MODEL_VALUE" in app_src and "직접 입력…" in app_src)

    core = ctx.eval("__StoryWeb.DEFAULT_CORE_RULES")
    for token in ["[시간축 분리]", "[인물 독립성]", "[문체 규칙]", "원작의 미래", "이유 없이 호의적", "순진한 학생으로 만들지 않는다", "*별표*", "넘겨짚거나 쓰지 않는다"]:
        check("DEFAULT_CORE_RULES contains: " + token, token in core)
    dsettings = jsjson("__StoryWeb.DEFAULT_SETTINGS")
    check("defaults: temperature 1.0, maxTokens 2200, lengthGuideOn true, model 3.8 flash, theme dark",
          dsettings["temperature"] == 1.0 and dsettings["maxTokens"] == 2200 and dsettings["lengthGuideOn"] is True
          and dsettings["model"] == "google/gemini-3.8-flash" and dsettings["theme"] == "dark", str(dsettings))
    check("defaults: historyWindow 32 (16 turns)", dsettings["historyWindow"] == 32, str(dsettings.get("historyWindow")))

    # 기억 용량 상한 (균형 선택형 설정)
    def _block(text, head, end):
        a = text.find(head)
        if a < 0:
            return ""
        b = text.find(end, a + len(head))
        return text[a:b if b >= 0 else None]

    c_blk = _block(sys_prompt, "[지금까지의 연대기", "══════════ [최근 기억 요약")
    s_blk = _block(sys_prompt, "[최근 기억 요약", "══════════ [주요 인물·개체")
    e_blk = _block(sys_prompt, "[주요 인물·개체 기억", "══════════ [미회수 떡밥")
    f_blk = _block(sys_prompt, "[미회수 떡밥", "══════════ [최근 사건 기록")
    ev_blk = _block(sys_prompt, "[최근 사건 기록", "══════════ [관련 기억")
    check("prompt caps: chronicles up to 10", c_blk.count("[연대기 ·") <= 10, str(c_blk.count("[연대기 ·")))
    check("prompt caps: summaries up to 8 (preset 10 → 8 shown)", s_blk.count("[요약 ·") == 8, str(s_blk.count("[요약 ·")))
    check("prompt caps: entities up to 30 (preset 17 → 17 shown)",
          len([l for l in e_blk.split("\n") if l.startswith("- [")]) == 17,
          str(len([l for l in e_blk.split("\n") if l.startswith("- [")])))
    check("prompt caps: foreshadowing up to 15 (preset 24 unresolved → 15 shown)",
          len([l for l in f_blk.split("\n") if l.startswith("- (T.")]) == 15,
          str(len([l for l in f_blk.split("\n") if l.startswith("- (T.")])))
    check("prompt caps: events up to 12 (preset 49 → 12 shown)",
          len([l for l in ev_blk.split("\n") if l.startswith("- (T.")]) == 12,
          str(len([l for l in ev_blk.split("\n") if l.startswith("- (T.")])))
    check("retrieveRelevant caps: events <= 8, entities <= 5, foreshadowing <= 5",
          len(rel["events"]) <= 8 and len(rel["entities"]) <= 5 and len(rel["foreshadowing"]) <= 5,
          str((len(rel["events"]), len(rel["entities"]), len(rel["foreshadowing"]))))
    rel_blk = _block(sys_with_rel, "[관련 기억 소환", "══════════ [진행 지침")
    if not rel_blk:
        rel_blk = _block(sys_with_rel, "[관련 기억 소환", "[진행 지침]")
    rel_lines_shown = len([l for l in rel_blk.split("\n") if l.startswith("- [")])
    check("related memory block shows up to 18 lines", rel_lines_shown <= 18,
          str(rel_lines_shown))

    # ------------------------------------------------------------------
    section("5. 프리셋 JSON 유효성")
    check("format == my-story-web-preset", preset.get("format") == "my-story-web-preset")
    check("no API key string in preset", "sk-or-" not in json.dumps(preset, ensure_ascii=False))
    check("messages == 133 (intro + 66 turns x2)", len(preset["messages"]) == 133, str(len(preset["messages"])))
    check("user turns == 66", preset["stats"]["userTurns"] == 66, str(preset["stats"]))
    check("last message truncated flag", preset["messages"][-1].get("truncated") is True
          and preset["messages"][-1]["content"] == "*톰은 거울 너머에서 들리는 덜컹거리는 기차 바퀴 소리와")
    check("world date/time/location updated to turn 65-66",
          preset["world"]["date_str"] == "1991년 9월 1일" and preset["world"]["time_str"] == "저녁 6:40"
          and preset["world"]["location"] == "호그와트 급행열차 내 화장실")
    check("world has all 8 fields filled", all(preset["world"].get(f) for f in
          ["date_str", "time_str", "location", "dormitory", "inventory", "vault_contents", "changed_past", "mystery_clues"]))
    mem = preset["memory"]
    check("entities == 17", len(mem["entities"]) == 17, str(len(mem["entities"])))
    check("events == 49", len(mem["events"]) == 49, str(len(mem["events"])))
    check("foreshadowing == 34 (24 unresolved / 10 resolved)",
          len(mem["foreshadowing"]) == 34
          and sum(1 for f in mem["foreshadowing"] if not f["resolved"]) == 24
          and sum(1 for f in mem["foreshadowing"] if f["resolved"]) == 10)
    check("summaries == 10", len(mem["summaries"]) == 10)
    check("chronicles == 4", len(mem["chronicles"]) == 4)
    check("lastSummarizedTurn == 61", preset["lastSummarizedTurn"] == 61)
    check("persona is 헤일리 송 (non-empty)", preset["persona"]["name"] == "헤일리 송" and len(preset["persona"]["text"]) > 200)
    check("systemPrompt len > 3000", len(preset["systemPrompt"]) > 3000, str(len(preset["systemPrompt"])))
    check("coreRules in preset == DEFAULT_CORE_RULES in app.js",
          preset["coreRules"].strip() == core.strip())
    check("generationHints no longer mention 3~6문단", "3~6문단" not in preset["generationHints"])
    check("turn 1..66 each have user+assistant pairs",
          all(sum(1 for m in preset["messages"] if m["turnNum"] == t and m["role"] == "user") == 1
              and sum(1 for m in preset["messages"] if m["turnNum"] == t and m["role"] == "assistant") == 1
              for t in range(1, 67)))

    # ------------------------------------------------------------------
    section("6. HTML/CSS 요구사항")
    check("viewport-fit=cover", 'viewport-fit=cover' in html)
    check("apple-mobile-web-app-capable", 'name="apple-mobile-web-app-capable"' in html and 'content="yes"' in html)
    check("apple-mobile-web-app-status-bar-style black-translucent", 'black-translucent' in html)
    check("manifest link + apple-touch-icon", 'rel="manifest"' in html and 'rel="apple-touch-icon"' in html)
    check("no external <script src=http(s)>", not re.search(r'<script[^>]+src="https?://', html))
    check("only local css/app.js included", bool(re.search(r'href="style\.css(\?v=\d+)?"', html)) and bool(re.search(r'src="app\.js(\?v=\d+)?"', html)))
    check("no CDN link rel stylesheet http(s)", not re.search(r'<link[^>]+href="https?://', html))
    check("index html contains all DOM ids referenced via dom.X",
          all(('id="' + i + '"') in html for i in set(re.findall(r'\bdom\.([A-Za-z0-9_]+)\b', app_src))))
    dom_ids = re.findall(r"var DOM_IDS = \[(.*?)\];", app_src, re.S)[0]
    ids = re.findall(r"'([A-Za-z0-9_]+)'", dom_ids)
    check("all DOM_IDS exist in index.html", all(('id="' + i + '"') in html for i in ids),
          str([i for i in ids if ('id="' + i + '"') not in html]))
    check("css uses env(safe-area-inset-bottom)", "env(safe-area-inset-bottom" in css)
    check("css uses env(safe-area-inset-top)", "env(safe-area-inset-top" in css)
    check("css no external @import", "@import" not in css)
    check("css has .dialogue and em.action rules", ".dialogue {" in css and "em.action {" in css)
    m_act = re.search(r"em\.action\s*\{([^}]*)\}", css)
    check("em.action uses muted gray var + italic (no yellow)",
          bool(m_act) and "font-style: italic" in m_act.group(1) and "var(--action)" in m_act.group(1)
          and "yellow" not in m_act.group(1).lower())
    check("css brace balance", css.count("{") == css.count("}"), str((css.count("{"), css.count("}"))))
    check("css has 1-row header + user bubble + streaming caret + sheet styles",
          all(s in css for s in ["#topbar", ".msg.user .bubble", ".stream-caret", ".sheet.open", ".msg-actions.open"]))
    check("html has stop button ⏹ 정지", 'id="btnStop"' in html and "⏹ 정지" in html)
    check("html has *행동* quick button & 💡 suggest button", 'id="btnAction"' in html and 'id="btnSuggest"' in html)
    check("style has single-border input focus-within", ".input-row:focus-within" in css and "#input:focus" in css and "box-shadow: none" in css)
    check("manifest JSON valid with icons", manifest["display"] == "standalone" and len(manifest["icons"]) == 3)

    # ------------------------------------------------------------------
    section("7. app.js 기능 키워드")
    for token in [
        "https://openrouter.ai/api/v1/chat/completions",
        "indexedDB.open(DB_NAME",
        "stream: true",
        "text/event-stream" if False else "data:",
        "reasoning: {",
        "exclude:",
        "DB_NAME = 'my_story_web'",
        "getAllMessages",
        "summarizePending",
        "applySummaryResult",
        "retrieveRelevant",
        "ver-prev",
        "ver-next",
        "save-edit",
        "regen",
        "delete",
        "AbortController",
        "controller.abort()",
        "usage = { include: true }",
        "presets/harry-potter-65.json",
        "my-story-web-backup",
        "settingsForExport",
        "apiKey",
        "apiKey: ''" if False else "apiKey",
        "addStatusExchange",
        "buildSuggestPrompt",
        "parseSuggestions",
        "8턴",
        "maybeAutoSummarize",
        "pendingTurns() >= 8",
        "lengthGuideOn",
        "temperature",
        "maxTokens"
    ]:
        check("app.js contains: " + token.replace("\n", " "), token in app_src)

    # API 키가 내보내기/프리셋에 새지 않는지: settingsForExport가 apiKey를 skip
    m_exp = re.search(r"function settingsForExport\(\)\s*\{(.*?)\n\}", app_src, re.S)
    check("settingsForExport excludes apiKey", bool(m_exp) and "k === 'apiKey'" in m_exp.group(1))

    # ------------------------------------------------------------------
    print("\n============================================")
    if failures:
        print("FAILED %d checks:" % len(failures))
        for f in failures:
            print(" - " + f)
        sys.exit(1)
    print("ALL CHECKS PASSED")
    print("preset bytes:", os.path.getsize(PRESET), "| app.js bytes:", len(app_src.encode("utf-8")),
          "| style.css bytes:", len(css.encode("utf-8")), "| index.html bytes:", len(html.encode("utf-8")))


if __name__ == "__main__":
    main()
