from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
MODELS_DIR = ROOT / "models"
WEB_DIR = ROOT / "web"
CONFIG_PATH = ROOT / "config.json"

DEFAULTS: dict[str, Any] = {
    "name": "JARVIS",
    "user_title": "sir",
    "host": "127.0.0.1",
    "port": 8742,
    "ollama_host": "http://127.0.0.1:11434",
    "ollama_model": "Gemma4",
    "ollama_fallback": ["qwen2.5-coder-3b-q3", "python-ai"],
    "whisper_bin": "whisper-cli",
    "whisper_model": "models/ggml-tiny.en.bin",
    "ffmpeg_bin": "ffmpeg",
    "voice": "Daniel",
    "voice_fallbacks": ["Samantha", "Alex", "Fred"],
    "wake_words": ["jarvis", "hey jarvis", "ok jarvis"],
    "speak_replies": True,
}


def load() -> dict[str, Any]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    cfg = dict(DEFAULTS)
    if CONFIG_PATH.exists():
        cfg.update(json.loads(CONFIG_PATH.read_text()))
    else:
        CONFIG_PATH.write_text(json.dumps(DEFAULTS, indent=2) + "\n")
    return cfg


def whisper_model_path(cfg: dict[str, Any]) -> Path:
    path = Path(cfg["whisper_model"])
    if not path.is_absolute():
        path = ROOT / path
    return path
