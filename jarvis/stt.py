from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from jarvis.config import whisper_model_path


class SpeechToText:
    def __init__(self, cfg: dict) -> None:
        self.cfg = cfg
        self.bin = shutil.which(cfg.get("whisper_bin", "whisper-cli")) or "whisper-cli"
        self.ffmpeg = shutil.which(cfg.get("ffmpeg_bin", "ffmpeg")) or "ffmpeg"
        self.model = whisper_model_path(cfg)

    @property
    def available(self) -> bool:
        return bool(shutil.which(self.bin)) and self.model.exists()

    def transcribe(self, audio_bytes: bytes, suffix: str = ".webm") -> str:
        if not self.available:
            raise RuntimeError("Whisper model is not installed. Run: python3 -m jarvis setup")
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / f"in{suffix}"
            wav = Path(tmp) / "in.wav"
            src.write_bytes(audio_bytes)
            conv = subprocess.run(
                [self.ffmpeg, "-y", "-i", str(src), "-ar", "16000", "-ac", "1", "-f", "wav", str(wav)],
                capture_output=True,
                text=True,
            )
            if conv.returncode != 0 or not wav.exists():
                raise RuntimeError(conv.stderr[-400:] or "ffmpeg failed to decode audio")
            proc = subprocess.run(
                [self.bin, "-m", str(self.model), "-f", str(wav), "-nt", "-np", "-t", "4"],
                capture_output=True,
                text=True,
            )
            text = (proc.stdout or "").strip()
            if not text:
                text = (proc.stderr or "").strip()
            return _clean_whisper(text)


def _clean_whisper(text: str) -> str:
    lines = []
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("whisper_") or s.startswith("ggml_") or s.startswith("main:") or s.startswith("system_info"):
            continue
        if "loading model" in s.lower() or s.startswith("["):
            continue
        lines.append(s)
    joined = " ".join(lines).strip()
    return joined
