from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import urllib.request

from jarvis.config import MODELS_DIR, ROOT, load, whisper_model_path

WHISPER_URL = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-tiny.en.bin"


def setup() -> None:
    cfg = load()
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    model = whisper_model_path(cfg)
    if not model.exists():
        print(f"Downloading offline STT model → {model}")
        urllib.request.urlretrieve(WHISPER_URL, model)
        print("Whisper model ready.")
    else:
        print(f"Whisper model already present: {model}")
    if shutil.which("ollama"):
        subprocess.Popen(["ollama", "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        print("Ollama launch requested.")
    else:
        print("Ollama not found. Install it for conversational replies; tools still work.")
    print("Setup complete.")


def serve() -> None:
    import uvicorn

    from jarvis.config import load as load_cfg
    from jarvis.llm import ensure_ollama_running

    cfg = load_cfg()
    ensure_ollama_running()
    uvicorn.run("jarvis.server:app", host=cfg["host"], port=int(cfg["port"]), reload=False)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="jarvis", description="Offline J.A.R.V.I.S. agent")
    parser.add_argument("command", nargs="?", default="serve", choices=["serve", "setup"])
    args = parser.parse_args(argv)
    if args.command == "setup":
        setup()
        return
    sys.path.insert(0, str(ROOT))
    serve()


if __name__ == "__main__":
    main()
