from __future__ import annotations

import ast
import datetime as dt
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any, Callable

from jarvis.config import DATA_DIR
from jarvis.memory import Memory

REMINDERS_SCRIPT = """
on run argv
    set taskName to item 1 of argv
    tell application "Reminders"
        set newReminder to make new reminder at end of (default list) with properties {name: taskName}
        return id of newReminder
    end tell
end run
"""

COMPLETE_SCRIPT = """
on run argv
    set reminderID to item 1 of argv
    tell application "Reminders"
        repeat with theList in lists
            repeat with theReminder in (reminders of theList)
                if id of theReminder is reminderID then
                    set completed of theReminder to true
                    return "ok"
                end if
            end repeat
        end repeat
    end tell
    return "missing"
end run
"""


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
            "add_task": self.add_task,
            "list_tasks": self.list_tasks,
            "complete_task": self.complete_task,
            "add_reminder": self.add_reminder,
            "list_reminders": self.list_reminders,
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

    # -- dispatch ---------------------------------------------------------

    def names(self) -> list[str]:
        return sorted(self.handlers)

    def run(self, name: str, args: dict[str, Any] | None = None) -> str:
        handler = self.handlers.get(name)
        if handler is None:
            return f"I do not have a tool called {name}."
        try:
            return str(handler(args or {}))
        except Exception as exc:  # a failed tool must not kill the turn
            return f"{name} failed: {_error_text(exc)}"

    # -- basics -----------------------------------------------------------

    def time_now(self, args: dict[str, Any]) -> str:
        return dt.datetime.now().strftime("%A %d %B %Y, %H:%M")

    def system_status(self, args: dict[str, Any]) -> str:
        lines: list[str] = []
        try:
            load = os.getloadavg()
            lines.append(f"load {load[0]:.2f} {load[1]:.2f} {load[2]:.2f}")
        except Exception:
            pass
        try:
            usage = shutil.disk_usage("/")
            lines.append(f"disk {usage.free / 1e9:.1f} GB free of {usage.total / 1e9:.1f} GB")
        except Exception:
            pass
        try:
            battery = _run(["pmset", "-g", "batt"])
            percent = re.search(r"(\d+)%", battery)
            state = "charging" if "charging" in battery else "on battery" if "Battery Power" in battery else "plugged in"
            if percent:
                lines.append(f"battery {percent.group(1)}% ({state})")
        except Exception:
            pass
        if shutil.which("vm_stat"):
            try:
                stats = _run(["vm_stat"])
                pages = sum(
                    int(match.group(1))
                    for match in re.finditer(r"Pages (?:free|inactive|speculative):\s+(\d+)", stats)
                )
                if pages:
                    lines.append(f"memory available ~{pages * 16384 / 1e9:.1f} GB")
            except Exception:
                pass
        return "\n".join(lines) if lines else "System readings are unavailable."

    # -- apps and files ---------------------------------------------------

    def open_app(self, args: dict[str, Any]) -> str:
        name = str(args.get("name") or args.get("app") or "").strip()
        if not name:
            return "Which application, sir?"
        try:
            _run(["open", "-a", name])
        except subprocess.CalledProcessError as exc:
            return f"I could not find an application called {name}. {_error_text(exc)}".strip()
        return f"Opening {name}."

    def open_path(self, args: dict[str, Any]) -> str:
        raw = str(args.get("path") or "").strip()
        if not raw:
            return "Which path, sir?"
        path = Path(raw).expanduser()
        if not path.exists():
            return f"{path} does not exist."
        _run(["open", str(path)])
        return f"Opening {path}."

    def search_files(self, args: dict[str, Any]) -> str:
        query = str(args.get("query") or "").strip()
        if not query:
            return "What should I search for?"
        if shutil.which("mdfind") is None:
            return "Spotlight search is unavailable on this machine."
        hits = _run(["mdfind", "-onlyin", str(Path.home()), query]).splitlines()
        if not hits:
            return f"No files matched {query}."
        return "\n".join(hits[:8])

    # -- memory -----------------------------------------------------------

    def remember(self, args: dict[str, Any]) -> str:
        fact = str(args.get("fact") or "").strip()
        if not fact:
            return "What should I remember?"
        return self.memory.remember(fact)

    def forget(self, args: dict[str, Any]) -> str:
        query = str(args.get("query") or "").strip()
        if not query:
            return "Forget what, sir?"
        return self.memory.forget(query)

    def recall(self, args: dict[str, Any]) -> str:
        return self.memory.recall(str(args.get("query") or ""))

    def add_note(self, args: dict[str, Any]) -> str:
        body = str(args.get("body") or args.get("text") or "").strip()
        title = str(args.get("title") or "").strip() or body[:40] or "Note"
        if not body:
            return "What should the note say?"
        return self.memory.add_note(title, body)

    def list_notes(self, args: dict[str, Any]) -> str:
        return self.memory.list_notes()

    # -- tasks, reminders, timers ----------------------------------------

    def add_task(self, args: dict[str, Any]) -> str:
        text = str(args.get("text") or "").strip()
        if not text:
            return "Which task should I add?"
        task = self.memory.add_task(text)
        if shutil.which("osascript") is None:
            self.memory.set_task_reminders_sync(task["id"], error="osascript is unavailable")
            return f"Task {task['id']} saved locally: {text}"
        try:
            reminder_id = _run(["osascript", "-e", REMINDERS_SCRIPT, text]).strip()
            if not reminder_id:
                raise RuntimeError("Reminders did not return an ID")
            self.memory.set_task_reminders_sync(task["id"], reminder_id=reminder_id, error=None)
        except Exception as exc:
            message = _error_text(exc)
            self.memory.set_task_reminders_sync(task["id"], error=message)
            return f"Task {task['id']} saved locally; Apple Reminders sync failed ({message})."
        return f"Task {task['id']} saved locally and in Apple Reminders: {text}"

    def list_tasks(self, args: dict[str, Any]) -> str:
        return self.memory.pending_tasks()

    def complete_task(self, args: dict[str, Any]) -> str:
        task, error = self.memory.find_task(str(args.get("query") or args.get("text") or ""))
        if error or task is None:
            return error or "I could not find that task."
        self.memory.complete_task(task["id"])
        note = ""
        reminder_id = task.get("reminders_id")
        if reminder_id and shutil.which("osascript"):
            try:
                _run(["osascript", "-e", COMPLETE_SCRIPT, str(reminder_id)])
            except Exception as exc:
                note = f" (Apple Reminders could not be updated: {_error_text(exc)})"
        return f"Task completed: {task['text']}{note}"

    def add_reminder(self, args: dict[str, Any]) -> str:
        text = str(args.get("text") or "").strip()
        if not text:
            return "Remind you of what?"
        due = _parse_when(args.get("when"))
        item = self.memory.add_reminder(text, due)
        when_s = time.strftime("%H:%M", time.localtime(item["due"]))
        return f"Reminder set for {when_s}: {text}"

    def list_reminders(self, args: dict[str, Any]) -> str:
        return self.memory.pending_reminders()

    def timer(self, args: dict[str, Any]) -> str:
        text = str(args.get("text") or "Timer")
        when = str(args.get("when") or "in 10 minutes")
        if not text:
            return "Set a timer for what?"
        due = _parse_when(when)
        item = self.memory.add_timer(text, due)
        when_s = time.strftime("%H:%M", time.localtime(item["due"]))
        return f"Timer set for {when_s}: {text}"

    def list_timers(self, args: dict[str, Any]) -> str:
        return self.memory.pending_timers()

    # -- system -----------------------------------------------------------

    def set_volume(self, args: dict[str, Any]) -> str:
        try:
            percent = max(0, min(100, int(args.get("percent", args.get("volume", 50)))))
        except (TypeError, ValueError):
            return "Give me a volume between 0 and 100."
        _run(["osascript", "-e", f"set volume output volume {percent}"])
        return f"Volume set to {percent}%."

    def screenshot(self, args: dict[str, Any]) -> str:
        if shutil.which("screencapture") is None:
            return "Screen capture is unavailable on this machine."
        base = getattr(self.memory, "path", None)
        folder = (base.parent if base else DATA_DIR) / "screenshots"
        folder.mkdir(parents=True, exist_ok=True)
        dest = folder / f"shot-{time.strftime('%Y%m%d-%H%M%S')}.png"
        _run(["screencapture", "-x", str(dest)])
        if not dest.exists():
            return "The screen capture did not complete."
        return f"Screenshot saved to {dest}"

    def clipboard_get(self, args: dict[str, Any]) -> str:
        if shutil.which("pbpaste") is None:
            return "The clipboard is unavailable on this machine."
        text = subprocess.run(["pbpaste"], capture_output=True, text=True, timeout=5).stdout
        trimmed = text.strip()
        if not trimmed:
            return "The clipboard is empty."
        return trimmed[:2000]

    def clipboard_set(self, args: dict[str, Any]) -> str:
        text = str(args.get("text") or "")
        if not text:
            return "What should I copy?"
        if shutil.which("pbcopy") is None:
            return "The clipboard is unavailable on this machine."
        subprocess.run(["pbcopy"], input=text, text=True, timeout=5, check=True)
        return "Copied to the clipboard."

    def calculator(self, args: dict[str, Any]) -> str:
        expr = str(args.get("expr") or args.get("expression") or "").strip()
        if not expr:
            return "What should I calculate?"
        return _format_number(_safe_eval(expr))

    def play_pause(self, args: dict[str, Any]) -> str:
        try:
            _run(["osascript", "-e", 'tell application "Music" to playpause'])
        except Exception as exc:
            return f"I could not control Music. {_error_text(exc)}".strip()
        return "Toggled Music playback."

    def lock_screen(self, args: dict[str, Any]) -> str:
        if shutil.which("pmset") is None:
            return "Screen locking is unavailable on this machine."
        _run(["pmset", "displaysleepnow"])
        return "Locking the screen."

    def run_shortcut(self, args: dict[str, Any]) -> str:
        if shutil.which("shortcuts") is None:
            return "Shortcuts is unavailable on this machine."
        name = str(args.get("name") or "").strip()
        if not name:
            available = _run(["shortcuts", "list"]).splitlines()
            return "Available shortcuts:\n" + "\n".join(f"- {s}" for s in available[:15]) if available else "No shortcuts are defined."
        _run(["shortcuts", "run", name])
        return f"Ran the {name} shortcut."


def _run(cmd: list[str], timeout: float = 15.0) -> str:
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=True)
    return result.stdout or ""


def _error_text(exc: BaseException) -> str:
    if isinstance(exc, subprocess.CalledProcessError):
        stderr = (exc.stderr or "").strip()
        if stderr:
            return stderr.splitlines()[-1]
        return f"exit status {exc.returncode}"
    if isinstance(exc, subprocess.TimeoutExpired):
        return "timed out"
    return str(exc) or exc.__class__.__name__


def _parse_when(when: Any) -> float:
    """Turn a loose phrase like 'in 20 minutes' or 'at 14:30' into a timestamp."""
    now = time.time()
    if when is None:
        return now + 600
    phrase = str(when).strip().lower()
    if not phrase:
        return now + 600

    relative = re.search(r"(?:in\s+)?(\d+)\s*(seconds?|secs?|minutes?|mins?|hours?|hrs?|days?)", phrase)
    if relative and ("in " in f"in {phrase}" or phrase[0].isdigit()):
        amount = int(relative.group(1))
        unit = relative.group(2)
        if unit.startswith("sec"):
            return now + amount
        if unit.startswith("min"):
            return now + amount * 60
        if unit.startswith("hour") or unit.startswith("hr"):
            return now + amount * 3600
        if unit.startswith("day"):
            return now + amount * 86400

    clock = re.search(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", phrase)
    if clock and ("at " in phrase or ":" in phrase):
        hour = int(clock.group(1))
        minute = int(clock.group(2) or 0)
        meridiem = clock.group(3)
        if meridiem == "pm" and hour < 12:
            hour += 12
        if meridiem == "am" and hour == 12:
            hour = 0
        target = dt.datetime.now().replace(hour=hour, minute=minute, second=0, microsecond=0)
        if "tomorrow" in phrase or target.timestamp() <= now:
            target += dt.timedelta(days=1)
        return target.timestamp()

    try:
        return dt.datetime.fromisoformat(phrase).timestamp()
    except ValueError:
        pass

    return now + 600


_ALLOWED_NODES = (
    ast.Expression,
    ast.BinOp,
    ast.UnaryOp,
    ast.Constant,
    ast.Add,
    ast.Sub,
    ast.Mult,
    ast.Div,
    ast.FloorDiv,
    ast.Mod,
    ast.Pow,
    ast.USub,
    ast.UAdd,
)


def _safe_eval(expr: str) -> float | int:
    expression = expr.strip()
    if expression.endswith("%"):
        return _safe_eval(expression[:-1]) / 100
    if not re.fullmatch(r"[0-9+\-*/().% \t]+", expression):
        raise ValueError("unsupported characters in expression")
    tree = ast.parse(expression, mode="eval")
    for node in ast.walk(tree):
        if not isinstance(node, _ALLOWED_NODES):
            raise ValueError("unsupported operation in expression")
    value = eval(compile(tree, "<calculator>", "eval"), {"__builtins__": {}}, {})
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("expression did not evaluate to a number")
    return value


def _format_number(value: float | int) -> str:
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            raise ValueError("result is not a finite number")
        if value.is_integer():
            return str(int(value))
        return f"{value:.6f}".rstrip("0").rstrip(".")
    return str(value)
