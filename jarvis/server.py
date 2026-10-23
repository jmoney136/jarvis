from __future__ import annotations

import asyncio
import base64
import json
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from jarvis.agent import Agent
from jarvis.config import WEB_DIR, load
from jarvis.llm import OllamaClient, ensure_ollama_running
from jarvis.memory import Memory
from jarvis.stt import SpeechToText
from jarvis.tools import ToolBelt
from jarvis.tts import TextToSpeech

cfg = load()
memory = Memory()
llm = OllamaClient(cfg["ollama_host"], cfg["ollama_model"], cfg.get("ollama_fallback") or [])
tools = ToolBelt(memory)
agent = Agent(cfg, memory, llm, tools)
stt = SpeechToText(cfg)
tts = TextToSpeech(cfg)
clients: set[WebSocket] = set()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_ollama_running()
    await asyncio.sleep(0.4)
    await llm.connect()
    ticker = asyncio.create_task(_reminder_loop())
    yield
    ticker.cancel()


app = FastAPI(title="JARVIS", lifespan=lifespan)
if WEB_DIR.exists():
    app.mount("/assets", StaticFiles(directory=WEB_DIR), name="assets")


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


@app.get("/api/status")
async def status() -> dict[str, Any]:
    await llm.connect()
    return {
        "name": cfg["name"],
        "llm": {"available": llm.available, "model": llm.model, "error": llm.last_error},
        "stt": {"available": stt.available, "model": str(stt.model)},
        "tts": {"available": tts.available, "voice": tts.resolve_voice() if tts.available else None},
        "tools": tools.names(),
        "wake_words": cfg.get("wake_words", []),
    }


@app.post("/api/transcribe")
async def transcribe(file: UploadFile) -> dict[str, str]:
    data = await file.read()
    suffix = Path(file.filename or "clip.webm").suffix or ".webm"
    text = stt.transcribe(data, suffix=suffix)
    return {"text": text}


@app.post("/api/wakeword")
async def wakeword(file: UploadFile) -> dict[str, Any]:
    data = await file.read()
    suffix = Path(file.filename or "clip.webm").suffix or ".webm"
    text = stt.transcribe(data, suffix=suffix)
    lowered = text.lower()
    wake = [w.lower() for w in cfg.get("wake_words", [])]
    matched = any(w in lowered for w in wake)
    return {"text": text, "matched": matched}


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket) -> None:
    await ws.accept()
    clients.add(ws)
    await ws.send_json({"type": "hello", "status": await status()})
    try:
        while True:
            raw = await ws.receive()
            if raw.get("bytes"):
                try:
                    text = stt.transcribe(raw["bytes"], suffix=".webm")
                except Exception as exc:
                    await ws.send_json({"type": "error", "text": str(exc)})
                    continue
                await ws.send_json({"type": "transcript", "text": text})
                if text:
                    await _run_turn(ws, text, speak=True)
                continue
            message = raw.get("text")
            if not message:
                continue
            payload = json.loads(message)
            kind = payload.get("type")
            if kind == "chat":
                await _run_turn(ws, str(payload.get("text") or ""), speak=bool(payload.get("speak", True)))
            elif kind == "status":
                await ws.send_json({"type": "hello", "status": await status()})
    except WebSocketDisconnect:
        pass
    finally:
        clients.discard(ws)
    await ws.accept()
    clients.add(ws)
    await ws.send_json({"type": "hello", "status": await status()})
    try:
        while True:
            raw = await ws.receive()
            if raw.get("bytes"):
                try:
                    text = stt.transcribe(raw["bytes"], suffix=".webm")
                except Exception as exc:
                    await ws.send_json({"type": "error", "text": str(exc)})
                    continue
                await ws.send_json({"type": "transcript", "text": text})
                if text:
                    await _run_turn(ws, text, speak=True)
                continue
            message = raw.get("text")
            if not message:
                continue
            payload = json.loads(message)
            kind = payload.get("type")
            if kind == "chat":
                await _run_turn(ws, str(payload.get("text") or ""), speak=bool(payload.get("speak", True)))
            elif kind == "status":
                await ws.send_json({"type": "hello", "status": await status()})
    except WebSocketDisconnect:
        pass
    finally:
        clients.discard(ws)
    await ws.accept()
    clients.add(ws)
    await ws.send_json({"type": "hello", "status": await status()})
    try:
        while True:
            raw = await ws.receive()
            if raw.get("bytes"):
                try:
                    text = stt.transcribe(raw["bytes"], suffix=".webm")
                except Exception as exc:
                    await ws.send_json({"type": "error", "text": str(exc)})
                    continue
                await ws.send_json({"type": "transcript", "text": text})
                if text:
                    await _run_turn(ws, text, speak=True)
                continue
            message = raw.get("text")
            if not message:
                continue
            payload = json.loads(message)
            kind = payload.get("type")
            if kind == "chat":
                await _run_turn(ws, str(payload.get("text") or ""), speak=bool(payload.get("speak", True)))
            elif kind == "status":
                await ws.send_json({"type": "hello", "status": await status()})
    except WebSocketDisconnect:
        pass
    finally:
        clients.discard(ws)
    await ws.accept()
    clients.add(ws)
    await ws.send_json({"type": "hello", "status": await status()})
    try:
        while True:
            raw = await ws.receive()
            if raw.get("bytes"):
                try:
                    text = stt.transcribe(raw["bytes"], suffix=".webm")
                except Exception as exc:
                    await ws.send_json({"type": "error", "text": str(exc)})
                    continue
                await ws.send_json({"type": "transcript", "text": text})
                if text:
                    await _run_turn(ws, text, speak=True)
                continue
            message = raw.get("text")
            if not message:
                continue
            payload = json.loads(message)
            kind = payload.get("type")
            if kind == "chat":
                await _run_turn(ws, str(payload.get("text") or ""), speak=bool(payload.get("speak", True)))
            elif kind == "status":
                await ws.send_json({"type": "hello", "status": await status()})
    except WebSocketDisconnect:
        pass
    finally:
        clients.discard(ws)
    await ws.accept()
    clients.add(ws)
    await ws.send_json({"type": "hello", "status": await status()})
    try:
        while True:
            raw = await ws.receive()
            if raw.get("bytes"):
                try:
                    text = stt.transcribe(raw["bytes"], suffix=".webm")
                except Exception as exc:
                    await ws.send_json({"type": "error", "text": str(exc)})
                    continue
                await ws.send_json({"type": "transcript", "text": text})
                if text:
                    await _run_turn(ws, text, speak=True)
                continue
            message = raw.get("text")
            if not message:
                continue
            payload = json.loads(message)
            kind = payload.get("type")
            if kind == "chat":
                await _run_turn(ws, str(payload.get("text") or ""), speak=bool(payload.get("speak", True)))
            elif kind == "status":
                await ws.send_json({"type": "hello", "status": await status()})
    except WebSocketDisconnect:
        pass
    finally:
        clients.discard(ws)
    await ws.accept()
    clients.add(ws)
    await ws.send_json({"type": "hello", "status": await status()})
    try:
        while True:
            raw = await ws.receive()
            if raw.get("bytes"):
                try:
                    text = stt.transcribe(raw["bytes"], suffix=".webm")
                except Exception as exc:
                    await ws.send_json({"type": "error", "text": str(exc)})
                    continue
                await ws.send_json({"type": "transcript", "text": text})
                if text:
                    await _run_turn(ws, text, speak=True)
                continue
            message = raw.get("text")
            if not message:
                continue
            payload = json.loads(message)
            kind = payload.get("type")
            if kind == "chat":
                await _run_turn(ws, str(payload.get("text") or ""), speak=bool(payload.get("speak", True)))
            elif kind == "status":
                await ws.send_json({"type": "hello", "status": await status()})
    except WebSocketDisconnect:
        pass
    finally:
        clients.discard(ws)
    await ws.accept()
    clients.add(ws)
    await ws.send_json({"type": "hello", "status": await status()})
    try:
        while True:
            raw = await ws.receive()
            if raw.get("bytes"):
                try:
                    text = stt.transcribe(raw["bytes"], suffix=".webm")
                except Exception as exc:
                    await ws.send_json({"type": "error", "text": str(exc)})
                    continue
                await ws.send_json({"type": "transcript", "text": text})
                if text:
                    await _run_turn(ws, text, speak=True)
                continue
            message = raw.get("text")
            if not message:
                continue
            payload = json.loads(message)
            kind = payload.get("type")
            if kind == "chat":
                await _run_turn(ws, str(payload.get("text") or ""), speak=bool(payload.get("speak", True)))
            elif kind == "status":
                await ws.send_json({"type": "hello", "status": await status()})
    except WebSocketDisconnect:
        pass
    finally:
        clients.discard(ws)
    await ws.accept()
    clients.add(ws)
    await ws.send_json({"type": "hello", "status": await status()})
    try:
        while True:
            raw = await ws.receive()
            if raw.get("bytes"):
                try:
                    text = stt.transcribe(raw["bytes"], suffix=".webm")
                except Exception as exc:
                    await ws.send_json({"type": "error", "text": str(exc)})
                    continue
                await ws.send_json({"type": "transcript", "text": text})
                if text:
                    await _run_turn(ws, text, speak=True)
                continue
            message = raw.get("text")
            if not message:
                continue
            payload = json.loads(message)
            kind = payload.get("type")
            if kind == "chat":
                await _run_turn(ws, str(payload.get("text") or ""), speak=bool(payload.get("speak", True)))
            elif kind == "status":
                await ws.send_json({"type": "hello", "status": await status()})
    except WebSocketDisconnect:
        pass
    finally:
        clients.discard(ws)
    await ws.accept()
    clients.add(ws)
    await ws.send_json({"type": "hello", "status": await status()})
    try:
        while True:
            raw = await ws.receive()
            if raw.get("bytes"):
                try:
                    text = stt.transcribe(raw["bytes"], suffix=".webm")
                except Exception as exc:
                    await ws.send_json({"type": "error", "text": str(exc)})
                    continue
                await ws.send_json({"type": "transcript", "text": text})
                if text:
                    await _run_turn(ws, text, speak=True)
                continue
            message = raw.get("text")
            if not message:
                continue
            payload = json.loads(message)
            kind = payload.get("type")
            if kind == "chat":
                await _run_turn(ws, str(payload.get("text") or ""), speak=bool(payload.get("speak", True)))
            elif kind == "status":
                await ws.send_json({"type": "hello", "status": await status()})
    except WebSocketDisconnect:
        pass
    finally:
        clients.discard(ws)
    await ws.accept()
    clients.add(ws)
    await ws.send_json({"type": "hello", "status": await status()})
    try:
        while True:
            raw = await ws.receive()
            if raw.get("bytes"):
                try:
                    text = stt.transcribe(raw["bytes"], suffix=".webm")
                except Exception as exc:
                    await ws.send_json({"type": "error", "text": str(exc)})
                    continue
                await ws.send_json({"type": "transcript", "text": text})
                if text:
                    await _run_turn(ws, text, speak=True)
                continue
            message = raw.get("text")
            if not message:
                continue
            payload = json.loads(message)
            kind = payload.get("type")
            if kind == "chat":
                await _run_turn(ws, str(payload.get("text") or ""), speak=bool(payload.get("speak", True)))
            elif kind == "status":
                await ws.send_json({"type": "hello", "status": await status()})
    except WebSocketDisconnect:
        pass
    finally:
        clients.discard(ws)
    await ws.accept()
    clients.add(ws)
    await ws.send_json({"type": "hello", "status": await status()})
    try:
        while True:
            raw = await ws.receive()
            if raw.get("bytes"):
                try:
                    text = stt.transcribe(raw["bytes"], suffix=".webm")
                except Exception as exc:
                    await ws.send_json({"type": "error", "text": str(exc)})
                    continue
                await ws.send_json({"type": "transcript", "text": text})
                if text:
                    await _run_turn(ws, text, speak=True)
                continue
            message = raw.get("text")
            if not message:
                continue
            payload = json.loads(message)
            kind = payload.get("type")
            if kind == "chat":
                await _run_turn(ws, str(payload.get("text") or ""), speak=bool(payload.get("speak", True)))
            elif kind == "status":
                await ws.send_json({"type": "hello", "status": await status()})
    except WebSocketDisconnect:
        pass
    finally:
        clients.discard(ws)


async def _run_turn(ws: WebSocket, text: str, speak: bool, command: str | None = None) -> None:
    await ws.send_json({"type": "user", "text": text})
    final = ""
    async for event in agent.handle(text):
        await ws.send_json(event)
        if event.get("type") in {"assistant", "assistant_final"}:
            final = str(event.get("text") or "")
    if speak and final and cfg.get("speak_replies") and tts.available:
        audio = await asyncio.to_thread(tts.speak_to_aiff, final)
        if audio:
            await ws.send_json({"type": "audio", "mime": "audio/wav", "data": base64.b64encode(audio).decode("ascii")})


async def _reminder_loop() -> None:
    while True:
        await asyncio.sleep(8)
        due = memory.due_reminders()
        for item in due:
            payload = {
                "type": "reminder",
                "text": f"Reminder, {cfg.get('user_title', 'sir')}: {item['text']}",
            }
            dead = []
            for ws in list(clients):
                try:
                    await ws.send_json(payload)
                except Exception:
                    dead.append(ws)
            for ws in dead:
                clients.discard(ws)
    while True:
        await asyncio.sleep(8)
        due = memory.due_reminders()
        for item in due:
            payload = {
                "type": "reminder",
                "text": f"Reminder, {cfg.get('user_title', 'sir')}: {item['text']}",
            }
            dead = []
            for ws in list(clients):
                try:
                    await ws.send_json(payload)
                except Exception:
                    dead.append(ws)
            for ws in dead:
                clients.discard(ws)
    while True:
        await asyncio.sleep(8)
        due = memory.due_reminders()
        for item in due:
            payload = {
                "type": "reminder",
                "text": f"Reminder, {cfg.get('user_title', 'sir')}: {item['text']}",
            }
            dead = []
            for ws in list(clients):
                try:
                    await ws.send_json(payload)
                except Exception:
                    dead.append(ws)
            for ws in dead:
                clients.discard(ws)
