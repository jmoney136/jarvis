# J.A.R.V.I.S. — offline personal agent

A local Iron Man–style assistant for this Mac. Conversation runs through **Ollama** on localhost, speech-to-text through **whisper.cpp**, and speech through macOS **say**. No cloud APIs.

## What it can do

- Talk in the HUD (text or hold the orb / spacebar to speak)
- Open apps and home-folder paths
- Search files with Spotlight (`mdfind`)
- Remember facts, take notes, set reminders
- System diagnostics, volume, screenshots, clipboard, calculator
- Play/pause Music, lock the screen

## Run

```bash
cd ~/Desktop/jarvis
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 -m jarvis setup    # starts Ollama if needed, fetches tiny.en Whisper model once
python3 -m jarvis
```

Then open [http://127.0.0.1:8742](http://127.0.0.1:8742).

You already have local models (`Gemma4`, `qwen2.5-coder-3b-q3`). The first `setup` download is the only network step; after that it stays offline.

## Config

Edit `config.json` for model, voice, port, and how you want to be addressed.
