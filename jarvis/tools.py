from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Callable

from jarvis.memory import Memory
import time

class ToolBelt:
    def __init__(self, memory: Memory) -> None:
        self.memory = memory
        self.handlers: dict[str, Callable[[dict[str, Any]], str]] = {
            "time_now": self.time_now,
            "system_status": self.system_status,
            "open_app": self.open_app,
            "open_path": self.open_path,
            "search_files": self.search_files,
            "remember": self.remember,
            "forget": self.forget,
            "recall": self.recall,
            "add_note": self.add_note,
            "list_notes": self.list_notes,
            "add_reminder": self.add_reminder,
            "timer": self.timer,
            "list_timers": self.list_timers,
            "set_volume": self.set_volume,
            "screenshot": self.screenshot,
            "clipboard_get": self.clipboard_get,
            "clipboard_set": self.clipboard_set,
            "calculator": self.calculator,
            "play_pause": self.play_pause,
            "lock_screen": self.lock_screen,
            "run_shortcut": self.run_shortcut,
        }

    def add_reminder(self, args: dict[str, Any]) -> str:
        text = str(args.get("text") or "Reminder")
        if shutil.which("osascript") is None:
            raise RuntimeError("osascript is unavailable")

        script = """
        on run argv
            set taskName to item 1 of argv
            tell application "Reminders"
                set newReminder to make new reminder at end of (default list) with properties {name: taskName}
                return id of newReminder
            end tell
        end run
        """

        result = subprocess.run(
            ["osascript", "-e", script, text],
            capture_output=True,
            text=True,
            timeout=15,
            check=True,
        )
        reminder_id = result.stdout.strip()

        if not reminder_id:
            raise RuntimeError("Reminders did not return an ID for the new task")
        return reminder_id

    def timer(self, args: dict[str, Any]) -> str:
        text = str(args.get("text") or "Timer")
        when = str(args.get("when") or "in 10 minutes")
        if not text:
            return "Set a timer for what?"
        due = _parse_when(when)
        item = self.memory.add_timer(text, due)
        when_s = time.strftime("%H:%M", time.localtime(item['due']))
        return f"Timer set for {when_s}: {text}"

    # All existing methods continue here ...