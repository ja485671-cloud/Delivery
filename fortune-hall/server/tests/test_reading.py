"""AI 解讀模組測試：確認問題、提示詞組裝、mock 模式、OpenAI 供應商（用假 client，不花錢）。"""
import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app import content
from app.main import app
from app.reading import highlights, prompt, providers, schema, service

client = TestClient(app)
ME = {"name": "測試", "birth_date": "1998-08-19", "birth_time": "15:44", "gender": "男", "place": "台北市"}

CHART_REQUESTS = {
    "ziwei": ("/api/chart/ziwei", {**ME, "query_year": 2026}),
    "bazi": ("/api/chart/bazi", ME),
    "qimen": ("/api/chart/qimen", {"question": "該不該離職", "at": "2026-11-21T13:36:00", "city": "新北"}),
    "tarot": ("/api/chart/tarot", {"question": "感情", "spread": "three", "picks": [3, 50, 77]}),
    "yinyuan": ("/api/chart/yinyuan", {"a": ME, "b": {"birth_date": "1999-03-10", "gender": "女"}}),
}


@pytest.fixture(scope="module")
def charts():
    return {t: client.post(url, json=body).json() for t, (url, body) in CHART_REQUESTS.items()}


@pytest.fixture(autouse=True)
def _mock_mode(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "mock")
    monkeypatch.delenv("FAL_KEY", raising=False)   # 測試不要真的去合成語音（會花錢）


def test_teachers_list_and_detail():
    lst = client.get("/api/teachers").json()
    assert [t["id"] for t in lst] == list(content.TEACHERS)
    d = client.get("/api/teachers/ziwei").json()
    assert d["name"] == "天璣老人" and "knowledge" not in d["reading"]
    assert client.get("/api/teachers/nobody").status_code == 404


@pytest.mark.parametrize("teacher", content.TEACHERS)
def test_every_knowledge_ref_resolves(teacher):
    # persona.yaml 寫錯檔名或標題時，這裡會抓到
    text = content.knowledge(teacher)
    assert len(text) > 1000
    sp = prompt.system_prompt(teacher)
    assert content.persona(teacher)["name"] in sp and "{line_count}" not in sp


def test_ziwei_questions_auto_event(charts):
    qs = client.post("/api/reading/ziwei/questions", json={"chart": charts["ziwei"], "name": "小明"}).json()
    assert len(qs) == 3
    assert "{auto" not in json.dumps(qs, ensure_ascii=False)
    assert "歲那段時間" in qs[1]["ask"] and "purpose" not in qs[1]


def test_bazi_questions_auto_year(charts):
    qs = client.post("/api/reading/bazi/questions", json={"chart": charts["bazi"]}).json()
    assert "年這幾年" in qs[0]["ask"]


def test_yinyuan_questions_follow_mode(charts):
    qs = client.post("/api/reading/yinyuan/questions", json={"chart": charts["yinyuan"]}).json()
    assert qs[0]["id"] == "status"


@pytest.mark.parametrize("teacher", content.TEACHERS)
def test_mock_reading_highlights_are_valid(teacher, charts):
    body = {"chart": charts[teacher], "profile": {"name": "小明"},
            "answers": [{"id": "focus", "question": "最想問？", "answer": "事業"}]}
    r = client.post(f"/api/reading/{teacher}", json=body).json()
    assert r["source"] == "mock" and len(r["lines"]) >= 2
    codes = set(highlights.codes(teacher, charts[teacher]))
    exprs = content.persona(teacher)["profile"]["expressions"]
    assert any(line["highlight"] for line in r["lines"])
    for line in r["lines"]:
        assert set(line["highlight"]) <= codes and line["expression"] in exprs


def test_followup_mock(charts):
    r = client.post("/api/reading/tarot", json={"chart": charts["tarot"], "followup": "那他會回來嗎？"}).json()
    assert "那他會回來嗎" in r["lines"][0]["say"]


def test_clean_drops_bad_values():
    raw = {"lines": [{"say": "嗨", "highlight": ["palace:命宮", "palace:亂寫"], "expression": "dance"},
                     {"say": "  ", "highlight": [], "expression": "idle"}],
           "report_markdown": "x"}
    out = schema.clean(raw, ["palace:命宮"], ["idle", "smile"])
    assert out["lines"] == [{"say": "嗨", "highlight": ["palace:命宮"], "expression": "idle"}]
    with pytest.raises(ValueError):
        schema.clean({"lines": []}, [], ["idle"])


class FakeOpenAI:
    """模擬 OpenAI SDK：記下每次送出的參數。要 JSON（台詞）就回 payload，否則回 analysis 文字。"""

    def __init__(self, payload, analysis="## 總論\n開創型命盤。"):
        self.payload, self.analysis, self.calls = payload, analysis, []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    @property
    def sent(self):
        return self.calls[-1]

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        text = json.dumps(self.payload, ensure_ascii=False) if "response_format" in kwargs else self.analysis
        msg = SimpleNamespace(content=text, refusal=None)
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)])


LINE = {"say": "老夫看見了。", "highlight": ["palace:命宮"], "expression": "gaze"}


def test_openai_followup_sends_strict_schema(charts):
    # 追問：一步完成，schema 帶完整的點亮代號清單
    fake = FakeOpenAI({"lines": [LINE], "report_markdown": "## 命宮"})
    prov = providers.OpenAIProvider(client=fake, model="test-model")
    r = service.read("ziwei", chart=charts["ziwei"], profile={"name": "小明"}, answers=[],
                     followup="今年財運如何？", provider=prov)
    assert len(fake.calls) == 1
    assert r["source"] == "openai" and r["lines"][0]["highlight"] == ["palace:命宮"]
    rf = fake.sent["response_format"]
    assert fake.sent["model"] == "test-model" and rf["json_schema"]["strict"] is True
    item = rf["json_schema"]["schema"]["properties"]["lines"]["items"]
    assert "palace:命宮" in item["properties"]["highlight"]["items"]["enum"]
    assert "台灣繁體中文" in fake.sent["messages"][0]["content"]
    assert "小明" in fake.sent["messages"][1]["content"]


def test_two_step_reading_uses_analysis_as_report(charts):
    # 第一次解盤（紫微有 analysis.md）：先批命（自由寫作），再整理成台詞
    fake = FakeOpenAI({"lines": [LINE, {**LINE, "highlight": ["palace:不存在"]}]})
    prov = providers.OpenAIProvider(client=fake, model="test-model")
    r = service.read("ziwei", chart=charts["ziwei"], profile={"name": "小明"}, answers=[], provider=prov)
    first, second = fake.calls
    assert "response_format" not in first and "三方四正" in first["messages"][0]["content"]
    assert "排盤結果" in first["messages"][1]["content"]
    schema_sent = second["response_format"]["json_schema"]["schema"]
    assert "report_markdown" not in schema_sent["properties"]
    assert "開創型命盤" in second["messages"][1]["content"]        # 台詞依據第一步的分析
    assert r["report_markdown"].startswith("## 總論")
    assert r["lines"][1]["highlight"] == []                          # 不存在的代號被濾掉
    assert "usage" not in r                                          # 假 SDK 沒有回報用量


def test_openai_requires_config(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "openai")
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    r = client.post("/api/reading/tarot", json={"chart": {"cards": [], "spread_name": "x"}})
    assert r.status_code == 503 and "OPENAI_MODEL" in r.json()["error"]


# ---------- 逐段解盤（串流） ----------
from app.reading import stream  # noqa: E402

ANALYSIS = """# 小明 命盤分析

**排盤基本資料**：男命。

## 一、總論

**這是一張典型的開創型命盤。**

## 二、十二宮盤面

| 宮位 | 主星 |
|---|---|
| 命宮 | 七殺 |

## 三、命宮三方四正

### 成立的格局

- 殺破狼。

## 七、總結與建議

勇於開創。
"""


class FakeStreamProvider:
    name = "fake"

    def __init__(self, text=ANALYSIS):
        self.calls, self.sections, self.text = [], [], text

    def write_stream(self, *, system, user, cancelled=lambda: False):
        for i in range(0, len(self.text), 7):       # 一小塊一小塊送，測試段落切割
            yield self.text[i:i + 7]

    def generate(self, *, system, user, schema, cache_prefix=None):
        title = user.split("# 這一段：", 1)[1].split("\n", 1)[0]
        self.sections.append((title, (cache_prefix or "") + "\n\n" + user))
        return {"lines": [{"say": f"{title}第一句。", "highlight": ["palace:命宮", "亂寫"], "expression": "gaze"},
                          {"say": f"{title}第二句。", "highlight": [], "expression": "gaze"}]}


def test_splitter_sections():
    sp = stream.Splitter()
    secs = []
    for i in range(0, len(ANALYSIS), 5):
        secs += sp.feed(ANALYSIS[i:i + 5])
    secs += sp.close()
    assert [s.title for s in secs] == ["總論", "十二宮盤面", "命宮三方四正 › 成立的格局", "總結與建議"]
    assert [stream.spoken(s) for s in secs] == [True, False, True, True]


def test_stream_events_in_order(charts):
    prov = FakeStreamProvider()
    evs = list(stream.events("ziwei", chart=charts["ziwei"], profile={"name": "小明"}, answers=[],
                             provider=prov, script_provider=prov, synth=lambda t, text: f"https://x/{len(text)}.mp3"))
    lines = [e for e in evs if e["type"] == "line"]
    assert [e["i"] for e in lines] == list(range(6))
    assert lines[0]["say"] == "總論第一句。" and lines[-1]["say"] == "總結與建議第二句。"
    assert lines[0]["highlight"] == ["palace:命宮"]                    # 不合法的代號被濾掉
    assert sorted(e["i"] for e in evs if e["type"] == "audio") == list(range(6))
    assert any(e["type"] == "stage" and e["text"] == "命宮三方四正 › 成立的格局" for e in evs)
    report = next(e for e in evs if e["type"] == "report")["markdown"]
    assert report.startswith("# 小明 命盤分析") and "十二宮盤面" in report
    assert evs[-1]["type"] == "done" and evs[-1]["lines"] == 6
    # 第一段不寒暄以外、後面每段都帶總論當背景；最後一段才收尾
    users = dict(prov.sections)
    assert "第一段" in users["總論"] and "這張盤的總論" not in users["總論"]
    assert "這張盤的總論" in users["總結與建議"] and "最後一段" in users["總結與建議"]
    assert "不是最後一段" in users["命宮三方四正 › 成立的格局"]
    assert "前面已經念過的台詞" in users["總結與建議"] and "總論第一句" in users["總結與建議"]   # 避免重複


def test_small_subsections_are_merged(charts):
    text = "## 總論\n開創型。\n\n## 核心六宮\n\n### 命宮\n七殺。\n\n### 官祿\n破軍。\n\n## 運勢\n今年好。\n"
    prov = FakeStreamProvider(text)
    evs = list(stream.events("ziwei", chart=charts["ziwei"], profile={}, answers=[],
                             provider=prov, script_provider=prov, synth=lambda t, x: None))
    assert [t for t, _ in prov.sections] == ["總論", "核心六宮 › 命宮、官祿", "運勢"]
    assert evs[-1]["type"] == "done"


def test_stream_error_event(charts):
    class Broken(FakeStreamProvider):
        def generate(self, **kw):
            raise providers.ProviderError("AI 拒絕回答這次的請求")
    prov = Broken()
    evs = list(stream.events("ziwei", chart=charts["ziwei"], profile={}, answers=[],
                             provider=prov, script_provider=prov, synth=lambda t, x: None))
    assert evs[-1] == {"type": "error", "error": "AI 拒絕回答這次的請求"}


def test_stream_endpoint_mock(charts):
    with client.stream("POST", "/api/reading/ziwei/stream", json={"chart": charts["ziwei"], "profile": {"name": "小明"}}) as r:
        assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
        evs = [json.loads(ln[6:]) for ln in r.iter_lines() if ln.startswith("data: ")]
    assert evs[0]["type"] == "stage" and evs[-1]["type"] == "done"
    assert sum(e["type"] == "line" for e in evs) == evs[-1]["lines"] >= 2


def test_daily_quota(monkeypatch, charts):
    from app import quota
    monkeypatch.setenv("READING_DAILY_LIMIT", "1")
    monkeypatch.setattr(quota, "_used", {})
    body = {"chart": charts["tarot"]}
    assert client.post("/api/reading/tarot", json=body).status_code == 200
    r = client.post("/api/reading/tarot", json=body)
    assert r.status_code == 429 and "用完" in r.json()["detail"]


@pytest.mark.parametrize("teacher", content.TEACHERS)
def test_every_teacher_streams_and_has_voice(teacher, charts):
    # 五位老師都走「先批命、再逐段講盤」，也都有自己的聲音
    assert content.teacher_analysis(teacher), f"{teacher} 缺 analysis.md"
    assert (content.persona(teacher).get("tts") or {}).get("voice_id")
    sp = prompt.analysis_system(teacher)
    assert "總論" in sp or "定調" in sp
    with client.stream("POST", f"/api/reading/{teacher}/stream", json={"chart": charts[teacher]}) as r:
        evs = [json.loads(ln[6:]) for ln in r.iter_lines() if ln.startswith("data: ")]
    assert evs[-1]["type"] == "done" and evs[-1]["lines"] >= 1
    codes = set(highlights.codes(teacher, charts[teacher]))
    assert all(set(e["highlight"]) <= codes for e in evs if e["type"] == "line")


def test_claude_errors_are_friendly():
    from app.reading.claude_provider import friendly

    class Fake(Exception):
        status_code = 400
    e = friendly(Fake("Error code: 400 - {'message': 'Your credit balance is too low to access the Anthropic API.'}"))
    assert "額度用完" in str(e) and "credit" not in str(e)
    class Busy(Exception):
        status_code = 529
    assert "忙線" in str(friendly(Busy("overloaded")))
