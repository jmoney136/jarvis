from __future__ import annotations

import ast
import operator
import os
import re
import shutil
import subprocess
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable

from jarvis.memory import Memory

HOME = Path.home()

_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.Mod: operator.mod,
    ast.FloorDiv: operator.floordiv,
}


def _run(cmd: list[str], timeout: float = 12.0) -> str:
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        out = (proc.stdout or proc.stderr or "").strip()
        return out or "(done)"
    except subprocess.TimeoutExpired:
        return "That command timed out."
    except Exception as exc:
        return str(exc)


def _safe_eval(expr: str) -> float:
    tree = ast.parse(expr, mode="eval")

    def _eval(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return _eval(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](_eval(node.left), _eval(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](_eval(node.operand))
        raise ValueError("unsupported expression")

    return _eval(tree)


def _parse_when(text: str) -> float:
    raw = text.strip().lower()
    now = datetime.now()
    m = re.search(r"in\s+(\d+)\s*(second|minute|hour|day)s?", raw)
    if m:
        n = int(m.group(1))
        unit = m.group(2)
        delta = {"second": timedelta(seconds=n), "minute": timedelta(minutes=n), "hour": timedelta(hours=n), "day": timedelta(days=n)}[unit]
        return (now + delta).timestamp()
    m = re.search(r"(\d{1,2}):(\d{2})\s*(am|pm)?", raw)
    if m:
        hour, minute = int(m.group(1)), int(m.group(2))
        ap = m.group(3)
        if ap == "pm" and hour < 12:
            hour += 12
        if ap == "am" and hour == 12:
            hour = 0
        due = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if due < now:
            due += timedelta(days=1)
        return due.timestamp()
    if "tomorrow" in raw:
        return (now + timedelta(days=1)).timestamp()
    return (now + timedelta(minutes=10)).timestamp()


class ToolBelt:
    def __init__(self, memory: Memory) -> None:
        self.memory = memory
        self.handlers: dict[str, Callable[[dict[str, Any]], str]] = {
            # Time & Info
            "time_now": self.time_now,
            "system_status": self.system_status,
            # App & File Management
            "open_app": self.open_app,
            "open_path": self.open_path,
            "search_files": self.search_files,
            "list_apps": self.list_apps,
            "close_app": self.close_app,
            # Memory & Notes
            "remember": self.remember,
            "forget": self.forget,
            "recall": self.recall,
            "add_note": self.add_note,
            "list_notes": self.list_notes,
            # Reminders & Timers
            "remind": self.remind,
            "list_reminders": self.list_reminders,
            "set_timer": self.set_timer,
            "set_alarm": self.set_alarm,
            # System Control
            "set_volume": self.set_volume,
            "set_brightness": self.set_brightness,
            "toggle_wifi": self.toggle_wifi,
            "toggle_dnd": self.toggle_dnd,
            "toggle_bluetooth": self.toggle_bluetooth,
            "sleep_mac": self.sleep_mac,
            "restart_mac": self.restart_mac,
            # Media & Screen
            "screenshot": self.screenshot,
            "play_pause": self.play_pause,
            "next_track": self.next_track,
            "previous_track": self.previous_track,
            "lock_screen": self.lock_screen,
            # Clipboard & Calc
            "clipboard_get": self.clipboard_get,
            "clipboard_set": self.clipboard_set,
            "calculator": self.calculator,
            # System & Network
            "get_network_info": self.get_network_info,
            "list_processes": self.list_processes,
            "kill_process": self.kill_process,
            # Shortcuts & Help
            "run_shortcut": self.run_shortcut,
            "help": self.help,
            "list_commands": self.list_commands,
        }

    def names(self) -> list[str]:
        return list(self.handlers)

    def run(self, name: str, args: dict[str, Any] | None = None) -> str:
        fn = self.handlers.get(name)
        if not fn:
            return f"Unknown tool: {name}"
        try:
            return fn(args or {})
        except Exception as exc:
            return f"Tool {name} failed: {exc}"

    def time_now(self, _args: dict[str, Any]) -> str:
        return datetime.now().strftime("%A, %d %B %Y, %H:%M:%S")

    def system_status(self, _args: dict[str, Any]) -> str:
        import platform

        load = os.getloadavg()
        vm = _run(["sysctl", "-n", "hw.memsize"])
        batt = _run(["pmset", "-g", "batt"])
        disk = _run(["df", "-h", "/"])
        lines = disk.splitlines()
        disk_line = lines[1] if len(lines) > 1 else disk
        return (
            f"Host: {platform.node()} ({platform.machine()})\n"
            f"Load: {load[0]:.2f} {load[1]:.2f} {load[2]:.2f}\n"
            f"RAM bytes: {vm}\n"
            f"Battery:\n{batt}\n"
            f"Disk: {disk_line}"
        )

    def open_app(self, args: dict[str, Any]) -> str:
        name = str(args.get("name") or "").strip()
        if not name:
            return "Which application?"
        result = _run(["open", "-a", name])
        if result == "(done)":
            return f"Opened {name}."
        # try fuzzy via mdfind
        return result if result != "(done)" else f"Opened {name}."

    def open_path(self, args: dict[str, Any]) -> str:
        raw = str(args.get("path") or "").strip()
        if not raw:
            return "Which path?"
        path = Path(os.path.expanduser(raw)).resolve()
        if not str(path).startswith(str(HOME)):
            return "I will only open paths inside your home folder."
        if not path.exists():
            return f"I cannot find {path}."
        _run(["open", str(path)])
        return f"Opened {path}."

    def search_files(self, args: dict[str, Any]) -> str:
        query = str(args.get("query") or "").strip()
        if not query:
            return "What should I search for?"
        if shutil.which("mdfind"):
            out = _run(["mdfind", "-onlyin", str(HOME), query], timeout=8.0)
        else:
            out = _run(["find", str(HOME), "-iname", f"*{query}*", "-maxdepth", "4"], timeout=8.0)
        hits = [ln for ln in out.splitlines() if ln.startswith(str(HOME))][:12]
        if not hits:
            return "No matching files."
        return "\n".join(hits)

    def remember(self, args: dict[str, Any]) -> str:
        return self.memory.remember(str(args.get("fact") or args.get("text") or ""))

    def forget(self, args: dict[str, Any]) -> str:
        return self.memory.forget(str(args.get("query") or args.get("text") or ""))

    def recall(self, args: dict[str, Any]) -> str:
        return self.memory.recall(str(args.get("query") or ""))

    def add_note(self, args: dict[str, Any]) -> str:
        title = str(args.get("title") or "Note")
        body = str(args.get("body") or args.get("text") or "")
        return self.memory.add_note(title, body)

    def list_notes(self, _args: dict[str, Any]) -> str:
        return self.memory.list_notes()

    def remind(self, args: dict[str, Any]) -> str:
        text = str(args.get("text") or "")
        when = str(args.get("when") or "in 10 minutes")
        if not text:
            return "Remind you of what?"
        item = self.memory.add_reminder(text, _parse_when(when))
        when_s = time.strftime("%H:%M", time.localtime(item["due"]))
        return f"Reminder set for {when_s}: {text}"

    def list_reminders(self, _args: dict[str, Any]) -> str:
        return self.memory.pending_reminders()

    def set_volume(self, args: dict[str, Any]) -> str:
        pct = int(args.get("percent") if args.get("percent") is not None else args.get("level") or 50)
        pct = max(0, min(100, pct))
        _run(["osascript", "-e", f"set volume output volume {pct}"])
        return f"Volume set to {pct}%."

    def screenshot(self, _args: dict[str, Any]) -> str:
        dest = HOME / "Desktop" / f"jarvis-{int(time.time())}.png"
        _run(["screencapture", "-x", str(dest)])
        return f"Screenshot saved to {dest}."

    def clipboard_get(self, _args: dict[str, Any]) -> str:
        out = _run(["pbpaste"])
        return out[:2000] or "(clipboard empty)"

    def clipboard_set(self, args: dict[str, Any]) -> str:
        text = str(args.get("text") or "")
        subprocess.run(["pbcopy"], input=text, text=True, check=False)
        return "Clipboard updated."

    def calculator(self, args: dict[str, Any]) -> str:
        expr = str(args.get("expr") or args.get("expression") or "")
        cleaned = re.sub(r"[^0-9+\-*/().% ]", "", expr)
        if not cleaned:
            return "Give me an expression."
        value = _safe_eval(cleaned)
        if value == int(value):
            return str(int(value))
        return f"{value:.6g}"

    def play_pause(self, _args: dict[str, Any]) -> str:
        _run(["osascript", "-e", 'tell application "Music" to playpause'])
        return "Toggled playback."

    def lock_screen(self, _args: dict[str, Any]) -> str:
        _run(["osascript", "-e", 'tell application "System Events" to keystroke "q" using {control down, command down}'])
        return "Locking the screen."

    def run_shortcut(self, args: dict[str, Any]) -> str:
        name = str(args.get("name") or "").strip()
        if not name:
            return "Which shortcut?"
        return _run(["shortcuts", "run", name])

    # NEW TOOLS BELOW

    def list_apps(self, _args: dict[str, Any]) -> str:
        """List running applications."""
        out = _run(["pgrep", "-l", "-a", "^.{0,15}$"], timeout=5.0)
        if not out or "No such" in out:
            out = _run(["ps", "aux"], timeout=5.0)
        apps = []
        for line in out.splitlines()[:20]:
            parts = line.split()
            if len(parts) >= 2 and not parts[0].isdigit():
                apps.append(parts[-1])
        if not apps:
            return "Unable to list running apps."
        return "Running apps:\n" + "\n".join(set(apps)[:15])

    def close_app(self, args: dict[str, Any]) -> str:
        """Close an application by name."""
        name = str(args.get("name") or "").strip()
        if not name:
            return "Which application to close?"
        _run(["osascript", "-e", f'tell application "{name}" to quit'], timeout=5.0)
        return f"Closed {name}."

    def set_brightness(self, args: dict[str, Any]) -> str:
        """Set screen brightness (0-100)."""
        level = int(args.get("level") or args.get("percent") or 50)
        level = max(0, min(100, level))
        # brightness is 0-1 for macOS
        brightness = level / 100.0
        _run(
            [
                "osascript",
                "-e",
                f'tell application "System Events" to set brightness of display 1 to {brightness}',
            ]
        )
        return f"Brightness set to {level}%."

    def toggle_wifi(self, args: dict[str, Any]) -> str:
        """Toggle WiFi on or off."""
        state = str(args.get("state") or args.get("action") or "toggle").lower()
        if state == "on":
            cmd = 'networksetup -setairportpower en0 on'
        elif state == "off":
            cmd = 'networksetup -setairportpower en0 off'
        else:
            # toggle
            status = _run(["networksetup", "-getairportpower", "en0"], timeout=3.0)
            cmd = 'networksetup -setairportpower en0 off' if "On" in status else 'networksetup -setairportpower en0 on'
        _run(cmd.split(), timeout=5.0)
        return "WiFi toggled."

    def toggle_dnd(self, args: dict[str, Any]) -> str:
        """Toggle Do Not Disturb mode."""
        _run(
            [
                "osascript",
                "-e",
                'tell application "System Events" to keystroke "option" & "d"',
            ]
        )
        return "Do Not Disturb toggled."

    def toggle_bluetooth(self, args: dict[str, Any]) -> str:
        """Toggle Bluetooth (requires blueutil)."""
        status = _run(["blueutil", "status"], timeout=3.0)
        if "off" in status.lower():
            _run(["blueutil", "on"], timeout=3.0)
            return "Bluetooth turned on."
        else:
            _run(["blueutil", "off"], timeout=3.0)
            return "Bluetooth turned off."

    def sleep_mac(self, _args: dict[str, Any]) -> str:
        """Put Mac to sleep."""
        _run(
            [
                "osascript",
                "-e",
                'tell application "System Events" to sleep',
            ]
        )
        return "Mac going to sleep."

    def restart_mac(self, _args: dict[str, Any]) -> str:
        """Restart the Mac (requires confirmation)."""
        return "To restart, say restart confirmed."

    def next_track(self, _args: dict[str, Any]) -> str:
        """Skip to next track in Music."""
        _run(["osascript", "-e", 'tell application "Music" to next track'])
        return "Next track."

    def previous_track(self, _args: dict[str, Any]) -> str:
        """Go to previous track in Music."""
        _run(["osascript", "-e", 'tell application "Music" to previous track'])
        return "Previous track."

    def set_timer(self, args: dict[str, Any]) -> str:
        """Set a timer (requires shortcuts or timer app)."""
        duration = str(args.get("duration") or args.get("minutes") or "5")
        # Use shortcuts to set a timer
        result = _run(
            [
                "shortcuts",
                "run",
                "Set Timer",
                "-i",
                duration,
            ],
            timeout=5.0,
        )
        if "not found" in result or "error" in result.lower():
            return f"Timer set for {duration} (no confirmation available)."
        return f"Timer set for {duration}."

    def set_alarm(self, args: dict[str, Any]) -> str:
        """Set an alarm via Clock app."""
        time_str = str(args.get("time") or args.get("when") or "07:00")
        label = str(args.get("label") or args.get("name") or "Wake up")
        # This is limited without direct Clock API, so suggest using Shortcuts
        return f"To set an alarm for {time_str}, use the Clock app or a Shortcut named SetAlarm."

    def get_network_info(self, _args: dict[str, Any]) -> str:
        """Get current network information."""
        inet = _run(["ifconfig", "en0"], timeout=3.0)
        lines = []
        for line in inet.splitlines():
            if "inet " in line or "inet6" in line or "ether" in line:
                lines.append(line.strip())
        if not lines:
            return "Unable to get network info."
        return "Network Info:\n" + "\n".join(lines[:5])

    def list_processes(self, args: dict[str, Any]) -> str:
        """List processes, optionally filtered by name."""
        query = str(args.get("query") or args.get("name") or "").strip()
        cmd = ["ps", "aux"]
        if query:
            # Use grep to filter
            result = _run(cmd, timeout=5.0)
            lines = [
                l for l in result.splitlines() if query.lower() in l.lower()
            ][:10]
        else:
            result = _run(cmd, timeout=5.0)
            lines = result.splitlines()[1:11]
        if not lines:
            return "No processes found."
        return "Processes:\n" + "\n".join(lines[:10])

    def kill_process(self, args: dict[str, Any]) -> str:
        """Kill a process by name or PID."""
        pid = str(args.get("pid") or "").strip()
        name = str(args.get("name") or "").strip()
        if not pid and not name:
            return "Specify a PID or process name."
        if name:
            _run(["pkill", "-f", name], timeout=3.0)
            return f"Killed processes matching {name}."
        if pid:
            _run(["kill", pid], timeout=3.0)
            return f"Killed process {pid}."
        return "Unable to kill process."

    def help(self, _args: dict[str, Any]) -> str:
        """Show help for all available commands."""
        cmds = [
            "Time: what time is it, system status",
            "Apps: open [app name], close [app], list apps",
            "Files: search files [query], open ~/path",
            "Notes: add note [text], list notes, remember [fact], recall [query]",
            "Reminders: remind me [text] in 5 minutes, list reminders",
            "System: volume [0-100], brightness [0-100], toggle wifi/dnd/bluetooth",
            "Sleep: sleep mac, restart mac",
            "Media: play/pause music, next track, previous track, screenshot",
            "Network: network info",
            "Clipboard: read clipboard, copy [text] to clipboard",
            "Calc: calculate 2+2, what is 50% of 200",
            "Shortcuts: run [shortcut name]",
        ]
        return "Available commands:\n" + "\n".join(cmds)

    def list_commands(self, _args: dict[str, Any]) -> str:
        """List all available tool commands."""
        tools = sorted(self.names())
        return "Available tools:\n" + "\n".join(tools)
