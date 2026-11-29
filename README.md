# J.A.R.V.I.S. — offline personal agent

A local Iron Man–style assistant for this Mac. Conversation runs through **Ollama** on localhost, speech-to-text through **whisper.cpp**, and speech through macOS **say**. No cloud APIs.

## What it can do

- Talk in the HUD (text or hold the orb / spacebar to speak)
- Open apps and home-folder paths
- Search files with Spotlight (`mdfind`)
- Remember facts, take notes, manage a locally saved task list, and set reminders
- Sync tasks with the macOS Reminders app (grant automation permission when prompted)
- System diagnostics, volume, screenshots, clipboard, calculator
- Play/pause Music, lock the screen

## Run

```bash
cd ~/Desktop/jarvis
brew install whisper.cpp ffmpeg
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 -m jarvis setup    # starts Ollama if needed, fetches tiny.en Whisper model once
python3 -m jarvis
```

Then open [http://127.0.0.1:8742](http://127.0.0.1:8742).

You already have local models (`Gemma4`, `qwen2.5-coder-3b-q3`). After Homebrew dependencies and the Whisper model are installed, JARVIS runs locally.
Tasks are persisted in `data/memory.json`; if Reminders automation is unavailable, JARVIS keeps the local copy and reports the sync error.

## Config

Edit `config.json` for model, voice, port, and how you want to be addressed.
