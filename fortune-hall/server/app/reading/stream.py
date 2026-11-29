"""逐段解盤（串流）：一邊寫分析、一邊把寫好的段落整理成台詞、一邊合成語音。

一次完整的分析要寫 2～3 分鐘；整份寫完才開始講，客人要乾等。這裡改成：
  1. 批命：AI 串流寫完整分析（Markdown）。
  2. 每寫完一個段落（## 或 ### 標題為界），馬上另開一個呼叫，把這一段整理成幾句台詞。
  3. 每句台詞一出來就送去合成語音。
前端收到第一句和它的語音就能開始講，後面的邊講邊補上（講的速度比寫的速度慢很多）。

events() 依序產生事件（dict），main.py 以 Server-Sent Events 送給前端：
  {"type": "stage", "text": "命宮三方四正"}            正在寫的段落（等待時顯示）
  {"type": "line", "i": 0, "say", "highlight", "expression"}   第 i 句台詞（依順序）
  {"type": "audio", "i": 0, "url": "https://…" | null}         第 i 句的語音（順序不一定）
  {"type": "report", "markdown": "…"}                          完整分析（當成報告）
  {"type": "done", "lines": 32, "usage": {...}}                全部完成
  {"type": "error", "error": "…"}                              出錯（之後不會再有事件）
"""
from __future__ import annotations

import json
import queue
import re
import threading
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any, Callable, Iterator

from .. import content, tts
from . import highlights, mock, prompt, providers, schema

_HEADING = re.compile(r"^(#{2,3})\s+(.+?)\s*$")
_NUMBERING = re.compile(r"^([一二三四五六七八九十]+、|\d+[.、]\s*)")
# 不念的段落：整張盤面的表格（報告裡看就好）
_SKIP_TITLES = ("盤面", "十二宮總表")
_SKIP_EXACT = ("牌陣", "兩人的盤")


@dataclass
class Section:
    title: str          # 「命宮三方四正 › 成立的格局」
    body: str
    parent: str = ""    # 所屬的 ## 標題
    k: int = 0


MERGE_CHARS = 450       # 同一個 ## 底下的小段落合併到這個長度再整理（句數與呼叫次數都比較合理）


def clean_title(t: str) -> str:
    t = _NUMBERING.sub("", t.replace("*", "")).strip()
    return t


class Splitter:
    """把串流進來的 Markdown 依 ## / ### 標題切成段落；段落要等下一個標題出現才算寫完。"""

    def __init__(self) -> None:
        self.buf = ""
        self.parent = ""          # 目前的 ## 標題
        self.title: str | None = None
        self.lines: list[str] = []

    def feed(self, text: str) -> list[Section]:
        self.buf += text
        out: list[Section] = []
        while "\n" in self.buf:
            line, self.buf = self.buf.split("\n", 1)
            out += self._line(line)
        return out

    def close(self) -> list[Section]:
        out = self._line(self.buf) if self.buf else []
        self.buf = ""
        if (s := self._flush()):
            out.append(s)
        return out

    def _line(self, line: str) -> list[Section]:
        m = _HEADING.match(line.strip())
        if not m:
            self.lines.append(line)
            return []
        done = self._flush()
        title = clean_title(m.group(2))
        if len(m.group(1)) == 2:
            self.parent, self.title = title, title
        else:
            self.title = f"{self.parent} › {title}" if self.parent else title
        return [done] if done else []

    def _flush(self) -> Section | None:
        title, body = self.title, "\n".join(self.lines).strip()
        self.lines = []
        if title is None or not body.strip("-— \n"):
            return None   # 標題前的開場（排盤基本資料）、或只有標題沒有內文
        return Section(title=title, body=body, parent=self.parent)


def spoken(sec: Section) -> bool:
    if any(t in sec.title for t in _SKIP_TITLES) or sec.title in _SKIP_EXACT:
        return False
    rows = [ln for ln in sec.body.splitlines() if ln.strip()]
    table = sum(1 for ln in rows if ln.lstrip().startswith("|"))
    return len(rows) - table > 0


def _text_len(sec: Section) -> int:
    return len("\n".join(ln for ln in sec.body.splitlines() if not ln.lstrip().startswith("|")))


def line_budget(sec: Section) -> int:
    return max(1, min(5, round(_text_len(sec) / 230)))


def merge(a: Section, b: Section) -> Section:
    sub = b.title.split(" › ")[-1]
    title = f"{a.title}、{sub}" if " › " in a.title else f"{a.title} › {sub}"
    return Section(title=title, body=f"{a.body}\n\n### {sub}\n{b.body}", parent=a.parent)


def events(teacher: str, *, chart: dict[str, Any], profile: dict[str, Any], answers: list[dict[str, Any]],
           provider: Any = None, script_provider: Any = None, use_mock: bool | None = None,
           synth: Callable[[str, str], str | None] | None = None) -> Iterator[dict[str, Any]]:
    """產生解盤事件。客人中途離開（generator 被關閉）時，背景工作會盡快停下，不再花錢。"""
    q: queue.Queue = queue.Queue()
    stop = threading.Event()
    run = _Run(teacher, chart=chart, profile=profile, answers=answers, provider=provider,
               script_provider=script_provider, use_mock=use_mock, synth=synth, emit=q.put, stop=stop)
    worker = threading.Thread(target=run.main, daemon=True)
    worker.start()
    try:
        while True:
            ev = q.get()
            if ev is None:
                return
            yield ev
    finally:
        stop.set()


class _Run:
    def __init__(self, teacher, *, chart, profile, answers, provider, script_provider, use_mock, synth, emit, stop):
        self.teacher, self.chart, self.profile, self.answers = teacher, chart, profile, answers
        self.emit, self.stop = emit, stop
        if use_mock is None:
            use_mock = provider is None and providers.current() == "mock"
        self.use_mock = use_mock
        self.provider, self.script_provider = provider, script_provider
        self.synth = synth if synth is not None else _default_synth
        self.codes = highlights.codes(teacher, chart)
        self.exprs = content.persona(teacher)["profile"]["expressions"]
        self.n = 0                                   # 已送出的台詞數
        self.lock = threading.Lock()
        self.tts_pool = ThreadPoolExecutor(max_workers=6)
        self.tts_jobs: list[Future] = []

    # ---------- 主流程 ----------
    def main(self) -> None:
        try:
            if self.use_mock:
                self._mock()
            else:
                self._real()
            for f in self.tts_jobs:
                f.result()
            if not self.stop.is_set():
                self.emit({"type": "done", "lines": self.n, "usage": self._usage()})
        except Exception as exc:  # noqa: BLE001 — 任何錯誤都轉成事件，讓前端顯示
            if isinstance(exc, (providers.ProviderError, ValueError)):
                msg = str(exc)
            else:   # 程式錯誤：細節只寫進伺服器紀錄
                import logging
                logging.getLogger("fortune-hall").exception("解盤失敗")
                msg = "系統暫時出了點問題，請稍後再試"
            self.emit({"type": "error", "error": msg})
        finally:
            self.tts_pool.shutdown(wait=False, cancel_futures=True)
            self.emit(None)

    def _mock(self) -> None:
        raw = mock.build(self.teacher, self.chart, self.profile, None)
        out = schema.clean(raw, self.codes, self.exprs)
        self.emit({"type": "stage", "text": "總論"})
        self._send_lines(out["lines"])
        self.emit({"type": "report", "markdown": out["report_markdown"]})

    def _real(self) -> None:
        provider = self.provider or providers.get()
        script = self.script_provider or _script_provider(provider)
        self.provider, self.script_provider = provider, script
        system = prompt.analysis_system(self.teacher)
        user = prompt.analysis_user(chart=self.chart, profile=self.profile, answers=self.answers)
        script_system = prompt.system_prompt(self.teacher, with_knowledge=False)

        # 一次只整理一段、依順序：後一段要看到前面已經念過的台詞，才不會重複。
        # 整理一段約 5–10 秒，念一段要 30 秒以上，依序整理仍然來得及。
        pool = ThreadPoolExecutor(max_workers=1)
        pending: queue.Queue = queue.Queue()        # 依段落順序排隊的台詞工作
        lead: dict[str, str] = {}                    # 總論（給後面每一段當背景）
        titles: list[str] = []
        said: list[str] = []                         # 已經整理好的台詞
        errors: list[BaseException] = []

        def scripts_for(sec: Section, last: bool) -> list[dict[str, Any]]:
            shared, task = prompt.section_user(section=sec.title, body=sec.body, lead=lead.get("text"),
                                               before=titles[:sec.k], said=list(said), first=sec.k == 0,
                                               last=last, budget=line_budget(sec), profile=self.profile,
                                               codes=self.codes, expressions=self.exprs)
            raw = script.generate(system=script_system, user=task, cache_prefix=shared,
                                  schema=schema.json_schema(self.codes, self.exprs, with_report=False, enums=False))
            lines = schema.clean({**raw, "report_markdown": ""}, self.codes, self.exprs)["lines"]
            said.extend(line["say"] for line in lines)
            return lines

        def dispatch(sec: Section, last: bool) -> None:
            if not spoken(sec):
                return
            sec.k = len(titles)
            titles.append(sec.title)
            if sec.k == 0:
                lead["text"] = sec.body
            pending.put(pool.submit(scripts_for, sec, last))

        held: list[Section | None] = [None]          # 還在等同一大段的下一小段，湊夠長度再整理

        def offer(sec: Section) -> None:
            if not spoken(sec):
                return
            h = held[0]
            if h is None and not titles:               # 第一段（總論）不等，馬上整理
                dispatch(sec, last=False)
            elif h and h.parent == sec.parent and _text_len(h) < MERGE_CHARS:
                held[0] = merge(h, sec)
            else:
                if h:
                    dispatch(h, last=False)
                held[0] = sec

        def sender() -> None:          # 依順序把每段的台詞送出去
            try:
                while True:
                    fut = pending.get()
                    if fut is None or self.stop.is_set():
                        return
                    self._send_lines(fut.result())
            except BaseException as exc:  # noqa: BLE001
                errors.append(exc)
                self.stop.set()

        send_thread = threading.Thread(target=sender, daemon=True)
        send_thread.start()
        full: list[str] = []
        try:
            split = Splitter()
            chunks = (provider.write_stream(system=system, user=user, cancelled=self.stop.is_set)
                      if hasattr(provider, "write_stream") else iter([provider.write(system=system, user=user)]))
            stage = None
            for text in chunks:
                if self.stop.is_set():
                    break
                full.append(text)
                for sec in split.feed(text):        # 寫完的段落
                    offer(sec)
                if split.title and split.title != stage:     # 開始寫新的段落
                    stage = split.title
                    self.emit({"type": "stage", "text": stage})
            for sec in split.close():
                offer(sec)
            if held[0]:
                dispatch(held[0], last=True)            # 最後一段：收尾
        finally:
            pending.put(None)
            send_thread.join()
            pool.shutdown(wait=False, cancel_futures=True)
        if errors:
            raise errors[0]
        if self.stop.is_set():
            return
        if self.n == 0:
            raise ValueError("AI 沒有產生任何台詞")
        self.emit({"type": "report", "markdown": "".join(full).strip()})

    # ---------- 台詞與語音 ----------
    def _send_lines(self, lines: list[dict[str, Any]]) -> None:
        for line in lines:
            with self.lock:
                i = self.n
                self.n += 1
            self.emit({"type": "line", "i": i, **line})
            self.tts_jobs.append(self.tts_pool.submit(self._voice, i, line["say"]))

    def _voice(self, i: int, text: str) -> None:
        if self.stop.is_set():
            return
        try:
            url = self.synth(self.teacher, text)
        except Exception:  # noqa: BLE001 — 單句語音失敗就只顯示字幕
            url = None
        self.emit({"type": "audio", "i": i, "url": url})

    def _usage(self) -> dict[str, Any] | None:
        calls: list[dict[str, Any]] = []
        for p in {id(x): x for x in (self.provider, self.script_provider) if x is not None}.values():
            calls += getattr(p, "calls", [])
        if not calls:
            return None
        return {"calls": len(calls),
                "input_tokens": sum(c.get("input_tokens") or 0 for c in calls),
                "output_tokens": sum(c.get("output_tokens") or 0 for c in calls),
                "models": sorted({c["model"] for c in calls})}


def _default_synth(teacher: str, text: str) -> str | None:
    cfg = tts.config(teacher)
    if not cfg:
        return None
    return tts.synthesize(teacher, [text])[0]


def _script_provider(provider: Any) -> Any:
    """整理台詞是「改寫」不是「推算」，用比較快的設定（CLAUDE_SCRIPT_MODEL / CLAUDE_SCRIPT_EFFORT）。"""
    if getattr(provider, "name", "") == "claude":
        import os

        from .claude_provider import ClaudeProvider
        return ClaudeProvider(model=os.environ.get("CLAUDE_SCRIPT_MODEL") or provider.model,
                              effort=os.environ.get("CLAUDE_SCRIPT_EFFORT") or "low")
    return provider


def sse(ev: dict[str, Any]) -> str:
    return "data: " + json.dumps(ev, ensure_ascii=False) + "\n\n"
