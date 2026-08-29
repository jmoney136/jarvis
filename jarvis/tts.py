from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path


class TextToSpeech:
    def __init__(self, cfg: dict) -> None:
        self.voice = cfg.get("voice", "Daniel")
        self.fallbacks = cfg.get("voice_fallbacks", ["Samantha", "Alex"])
        self.ffmpeg = shutil.which("ffmpeg")
        self._resolved: str | None = None

    def resolve_voice(self) -> str:
        if self._resolved:
            return self._resolved
        available = _list_voices()
        for name in [self.voice, *self.fallbacks]:
            if any(v.lower().startswith(name.lower()) for v in available):
                self._resolved = name
                return name
        self._resolved = available[0] if available else "Alex"
        return self._resolved

    @property
    def available(self) -> bool:
        return shutil.which("say") is not None

    def speak_to_aiff(self, text: str) -> bytes:
        voice = self.resolve_voice()
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "out.aiff"
            subprocess.run(
                ["say", "-v", voice, "-o", str(dest), "--", text[:800]],
                check=False,
                capture_output=True,
            )
            if not dest.exists():
                return b""
            if self.ffmpeg:
                wav = Path(tmp) / "out.wav"
                subprocess.run(
                    [self.ffmpeg, "-y", "-i", str(dest), "-ar", "22050", "-ac", "1", str(wav)],
                    capture_output=True,
                )
                if wav.exists():
                    return wav.read_bytes()
            return dest.read_bytes()


def _list_voices() -> list[str]:
    proc = subprocess.run(["say", "-v", "?"], capture_output=True, text=True)
    names = []
    for line in (proc.stdout or "").splitlines():
        if line.strip():
            names.append(line.split()[0])
    return names
