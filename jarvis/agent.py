from __future__ import annotations

import json
import re
from collections.abc import AsyncIterator
from typing import Any

from jarvis.llm import SYSTEM_PROMPT, OllamaClient
from jarvis.memory import Memory
from jarvis.tools import ToolBelt

TOOL_RE = re.compile(r"<tool\s+name=\"([a-zA-Z0-9_]+)\"\s*>(.*?)</tool>", re.S)
INTENT_PATTERNS: list[tuple[str, re.Pattern[str], dict[str, Any] | None]] = [
    ("time_now", re.compile(r"\b(what('s| is) the time|what time is it|current time|date today)\b", re.I), {}),
    ("system_status", re.compile(r"\b(system status|how('s| is) the (?:system|machine)|cpu|battery|diagnostics)\b", re.I), {}),
    ("play_pause", re.compile(r"\b(play|pause|toggle)\b.*\b(music|song|track)\b|\b(play|pause) music\b", re.I), {}),
    ("lock_screen", re.compile(r"\b(lock (?:the )?screen|lock the mac)\b", re.I), {}),
    ("screenshot", re.compile(r"\b(screenshot|capture (?:the )?screen)\b", re.I), {}),
    ("list_notes", re.compile(r"\b(list|show) notes\b", re.I), {}),
    ("list_reminders", re.compile(r"\b(list|show) reminders\b", re.I), {}),
    ("clipboard_get", re.compile(r"\b(what('s| is) on (?:the )?clipboard|read clipboard)\b", re.I), {}),
]


class Agent:
    def __init__(self, cfg: dict[str, Any], memory: Memory, llm: OllamaClient, tools: ToolBelt) -> None:
        self.cfg = cfg
        self.memory = memory
        self.llm = llm
        self.tools = tools
        self.title = cfg.get("user_title", "sir")

    def strip_wake(self, text: str) -> str:
        t = text.strip()
        for w in self.cfg.get("wake_words", []):
            if t.lower().startswith(w.lower()):
                t = t[len(w) :].lstrip(",. ")
        return t.strip()

    def _fast_intent(self, text: str) -> tuple[str, dict[str, Any]] | None:
        low = text.lower().strip()
        m = re.search(r"\bopen (?:app |application )?(?P<name>.+)$", low)
        if m and "open path" not in low:
            name = m.group("name").strip(" .")
            if name and not name.startswith(("~", "/", ".")):
                return "open_app", {"name": name.title() if len(name) < 4 else name}
        m = re.search(r"\b(?:open|show) (?:folder |file )?(?P<path>~?/[\w./ -]+)", text)
        if m:
            return "open_path", {"path": m.group("path")}
        m = re.search(r"\b(?:set )?(?:the )?volume (?:to )?(\d{1,3})", low)
        if m:
            return "set_volume", {"percent": int(m.group(1))}
        m = re.search(r"\b(?:what do you remember|recall)(?: about (?P<q>.+))?", text, re.I)
        if m:
            return "recall", {"query": m.group("q") or ""}
        m = re.search(r"^\s*(?:please\s+)?remember (?:that )?(?P<fact>.+)", text, re.I)
        if m:
            return "remember", {"fact": m.group("fact")}
        m = re.search(
            r"\bremind me (?:to |that )?(?P<text>.+?)(?:\s+(?P<when>in \d+\s+\w+|at \d{1,2}:\d{2}(?:\s*[ap]m)?))?\s*$",
            text,
            re.I,
        )
        if m:
            return "add_reminder", {"text": m.group("text"), "when": m.group("when") or "in 10 minutes"}
        m = re.search(
            r"\b(?:set|start|create)\s+(?:a\s+)?timer\s+(?:for|in)\s+"
            r"(?P<duration>\d+\s*(?:seconds?|minutes?|hours?|days?))"
            r"(?:\s+(?:to|for)\s+(?P<text>[^,.!?]+))?",
            text,
            re.I,
        )
        if m:
            duration = " ".join(m.group("duration").split())
            task = (m.group("text") or "Timer").strip()
            return "timer", {"text": task, "when": f"in {duration}"}
        m = re.search(
            r"\b(?:add|create|save)\s+(?:a\s+)?(?:task|to-?do)(?:\s+(?:to|for))?[:\s]+(?P<text>.+)",
            text,
            re.I,
        )
        if m:
            return "add_task", {"text": m.group("text").strip()}
        m = re.search(r"\b(?:list|show|what are my)\s+(?:my\s+)?(?:tasks|to-?dos)\b", text, re.I)
        if m:
            return "list_tasks", {}
        m = re.search(r"\b(?:list|show)\s+(?:my\s+)?timers\b", text, re.I)
        if m:
            return "list_timers", {}
        m = re.search(
            r"\b(?:complete|finish|mark)\s+(?:the\s+)?(?:task\s+)?(?P<query>.+?)(?:\s+(?:as\s+)?done)?$",
            text,
            re.I,
        )
        if m:
            return "complete_task", {"query": m.group("query").strip()}
        m = re.search(r"\b(?:note|take a note)[:\s]+(?P<body>.+)", text, re.I)
        if m:
            body = m.group("body")
            return "add_note", {"title": body[:40], "body": body}
        m = re.search(r"\b(search files|find file|find files) (?:for )?(?P<q>.+)", text, re.I)
        if m:
            return "search_files", {"query": m.group("q")}
        m = re.search(r"^(?:calculate|what(?:'s| is)|compute)\s+([0-9+*/().% -]+)$", text, re.I)
        if m:
            return "calculator", {"expr": m.group(1)}
        if re.fullmatch(r"[0-9+*/().% -]+", text) and any(c in text for c in "+-*/"):
            return "calculator", {"expr": text}
        for name, pat, args in INTENT_PATTERNS:
            if pat.search(text):
                return name, args or {}
        return None

    async def handle(self, user_text: str) -> AsyncIterator[dict[str, Any]]:
        text = self.strip_wake(user_text)
        if not text:
            yield {"type": "assistant", "text": f"Yes, {self.title}?"}
            return

        intent = self._fast_intent(text)
        if intent:
            name, args = intent
            yield {"type": "tool", "name": name, "args": args, "status": "running"}
            result = self.tools.run(name, args)
            yield {"type": "tool", "name": name, "args": args, "status": "done", "result": result}
            spoken = self._narrate_tool(name, result)
            self.memory.append_history("user", text)
            self.memory.append_history("assistant", spoken)
            yield {"type": "assistant", "text": spoken}
            return

        if not await self.llm.ensure():
            spoken = (
                f"The local language model is offline, {self.title}. "
                f"I can still open apps, take notes, set reminders, search files, and run diagnostics. "
                f"{self.llm.last_error}".strip()
            )
            yield {"type": "assistant", "text": spoken}
            return

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT.format(title=self.title) + "\n" + self.memory.context_blurb()},
            *self.memory.recent_history(),
            {"role": "user", "content": text},
        ]

        for _round in range(4):
            acc: list[str] = []
            streamed = False
            async for token in self.llm.stream(messages):
                acc.append(token)
                sofar = "".join(acc)
                if "<tool" in sofar:
                    continue
                streamed = True
                yield {"type": "assistant_delta", "text": token}
            raw = "".join(acc).strip()
            call = _parse_tool(raw)
            if not call:
                clean = _strip_tool_xml(raw) or raw or f"I have nothing on that, {self.title}."
                self.memory.append_history("user", text)
                self.memory.append_history("assistant", clean)
                if streamed:
                    yield {"type": "assistant_final", "text": clean}
                else:
                    yield {"type": "assistant", "text": clean}
                return
            name, args = call
            yield {"type": "tool", "name": name, "args": args, "status": "running"}
            result = self.tools.run(name, args)
            yield {"type": "tool", "name": name, "args": args, "status": "done", "result": result}
            messages.append({"role": "assistant", "content": raw})
            messages.append({"role": "user", "content": f"TOOL_RESULT {name}: {result}"})

        fallback = f"I hit the tool loop limit, {self.title}."
        yield {"type": "assistant", "text": fallback}

    def _narrate_tool(self, name: str, result: str) -> str:
        if name == "time_now":
            return f"It is {result}, {self.title}."
        if name == "calculator":
            return f"That comes to {result}."
        if name == "remember":
            return f"I'll keep that in mind, {self.title}."
        return result


def _parse_tool(raw: str) -> tuple[str, dict[str, Any]] | None:
    m = TOOL_RE.search(raw)
    if not m:
        return None
    name = m.group(1)
    body = m.group(2).strip()
    args: dict[str, Any] = {}
    if body:
        try:
            parsed = json.loads(body)
            if isinstance(parsed, dict):
                args = parsed
        except json.JSONDecodeError:
            args = {"text": body}
    return name, args


def _strip_tool_xml(raw: str) -> str:
    return TOOL_RE.sub("", raw).strip()