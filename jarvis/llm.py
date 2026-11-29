from __future__ import annotations

import json
import shutil
import subprocess
from collections.abc import AsyncIterator
from typing import Any

import httpx

SYSTEM_PROMPT = """You are J.A.R.V.I.S., an offline personal operations assistant running locally on this Mac.
Speak like a composed British valet: concise, precise, lightly dry. Never grovel. Never mention models, Ollama, prompts, or that you are an AI.
Address the user as {title} unless they ask otherwise.

You can call tools. When a tool is required, output ONLY this XML (no extra prose):
<tool name="TOOL_NAME">{{JSON_ARGS}}</tool>

Available tools:
- time_now {{}}
- system_status {{}}
- open_app {{"name": "Safari"}}
- open_path {{"path": "~/Desktop"}}
- search_files {{"query": "invoice 2024"}}
- remember {{"fact": "user prefers tea"}}
- forget {{"query": "tea"}}
- recall {{"query": "optional"}}
- add_note {{"title": "...", "body": "..."}}
- list_notes {{}}
- add_task {{"text": "prepare the quarterly report"}}
- list_tasks {{}}
- complete_task {{"query": "quarterly report or task ID"}}
- remind {{"text": "...", "when": "in 20 minutes"}}
- list_reminders {{}}
- timer {{"text": "check the oven", "when": "in 10 minutes"}}
- list_timers {{}}
- set_volume {{"percent": 40}}
- screenshot {{}}
- clipboard_get {{}}
- clipboard_set {{"text": "..."}}
- calculator {{"expr": "12*8+3"}}
- play_pause {{}}
- lock_screen {{}}
- run_shortcut {{"name": "optional shortcut name"}}

After a tool result arrives, give a short spoken-style answer. If no tool is needed, answer directly.
Save requested to-dos with add_task, show them with list_tasks, and mark them complete with complete_task.
Tasks are stored locally even when Apple Reminders synchronization fails.
Use timer for countdowns and list_timers to report active timers.
Do not invent tool results. If something failed, say so plainly.
"""


class OllamaClient:
    def __init__(self, host: str, model: str, fallbacks: list[str]) -> None:
        self.host = host.rstrip("/")
        self.preferred = model
        self.fallbacks = fallbacks
        self.model = model
        self.available = False
        self.last_error = ""

    async def connect(self) -> None:
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                r = await client.get(f"{self.host}/api/tags")
                r.raise_for_status()
                full = [m.get("name", "") for m in r.json().get("models", [])]
                for candidate in [self.preferred, *self.fallbacks]:
                    match = next(
                        (
                            n
                            for n in full
                            if n == candidate
                            or n.startswith(candidate + ":")
                            or n.split(":")[0].lower() == candidate.lower()
                        ),
                        None,
                    )
                    if match:
                        self.model = match
                        self.available = True
                        self.last_error = ""
                        return
                if full:
                    self.model = full[0]
                    self.available = True
                    return
                self.last_error = "Ollama is running but has no models."
        except Exception as exc:
            self.last_error = str(exc)
            self.available = False

    async def ensure(self) -> bool:
        if self.available:
            return True
        await self.connect()
        return self.available

    async def chat(self, messages: list[dict[str, str]]) -> str:
        chunks: list[str] = []
        async for token in self.stream(messages):
            chunks.append(token)
        return "".join(chunks).strip()

    async def stream(self, messages: list[dict[str, str]]) -> AsyncIterator[str]:
        if not await self.ensure():
            yield ""
            return
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": True,
            "think": False,
            "options": {"temperature": 0.4, "num_ctx": 4096},
        }
        async with httpx.AsyncClient(timeout=120.0) as client:
            async with client.stream("POST", f"{self.host}/api/chat", json=payload) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line:
                        continue
                    data = json.loads(line)
                    token = data.get("message", {}).get("content", "")
                    if token:
                        yield token


def ensure_ollama_running() -> None:
    if shutil.which("ollama") is None:
        return
    try:
        httpx.get("http://127.0.0.1:11434/api/tags", timeout=1.0)
        return
    except Exception:
        subprocess.Popen(
            ["ollama", "serve"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
