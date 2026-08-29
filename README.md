# J.A.R.V.I.S. — offline personal agent

A local Iron Man–style assistant for this Mac. Conversation runs through **Ollama** on localhost, speech-to-text through **whisper.cpp**, and speech through macOS **say**. No cloud APIs.

## What it can do

### 🎤 Conversation & Memory
- Talk in the HUD (text or hold the orb / spacebar to speak)
- Remember facts, take notes, set reminders
- Natural conversation via local LLM

### 🚀 Application & File Management  
- Open apps and home-folder paths
- Close applications
- List running applications
- Search files with Spotlight (`mdfind`)

### 💾 Notes & Memory
- Take notes with titles and bodies
- Remember facts and information
- Recall stored facts with queries
- View all notes and reminders

### ⏰ Timers & Reminders
- Set reminders for specific times or relative durations (e.g., "in 5 minutes")
- Set alarms for wake-up times
- Set timers for cooking, work, etc.
- List all pending reminders

### 🎚️ System Control
- Adjust volume (0-100%)
- Control screen brightness (0-100%)
- Toggle WiFi on/off
- Toggle Do Not Disturb (Focus) mode
- Toggle Bluetooth on/off
- Put Mac to sleep
- Restart Mac (with confirmation)

### 🎵 Media & Screen
- Play/pause music
- Skip to next track
- Go to previous track
- Take screenshots
- Lock the screen

### 🌐 Network & System
- Get network connection info
- View running processes
- Kill processes by name or PID
- System diagnostics (CPU, memory, battery, disk)

### 📋 Utilities
- Calculator with expressions (e.g., "calculate 50% of 200")
- Clipboard read/write
- Run Shortcuts

### 📖 Help & Discovery
- `help` — show all available command categories
- `list commands` — show all available tools
- `list apps` — show running applications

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

## Example Commands

- **Time & Info**: "What time is it?", "System status", "Network info"
- **Apps**: "Open Safari", "Close Chrome", "List apps", "What's running?"
- **Files**: "Search files for photos", "Open ~/Documents"
- **Notes**: "Take note: buy milk", "What did I remember?", "List notes"
- **Reminders**: "Remind me to call mom in 5 minutes", "Set alarm for 7 AM", "Set timer 10 minutes"
- **System**: "Set volume 50", "Brightness 75", "Toggle WiFi", "Put Mac to sleep"
- **Media**: "Play music", "Next track", "Screenshot"
- **Calc**: "Calculate 2+2", "What is 50% of 1200?"
- **Help**: "What can you do?", "List commands", "Help"

## Config

Edit `config.json` for model, voice, port, and how you want to be addressed.

## Architecture

- **`agent.py`**: Intent recognition and tool orchestration
- **`tools.py`**: 40+ system commands and utilities
- **`llm.py`**: Ollama integration for conversational AI
- **`stt.py`**: Whisper speech-to-text
- **`tts.py`**: macOS native text-to-speech
- **`memory.py`**: Persistent facts, notes, and reminders
- **`server.py`**: FastAPI WebSocket server
- **`web/`**: Interactive web interface with visualizations

