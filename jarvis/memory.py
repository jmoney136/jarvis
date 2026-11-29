from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from typing import Any

from jarvis.config import DATA_DIR


class Memory:
    def __init__(self) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        self.path = DATA_DIR / "memory.json"
        self.data = self._load()

    def _load(self) -> dict[str, Any]:
        if self.path.exists():
            data = json.loads(self.path.read_text())
            data.setdefault("tasks", [])
            data.setdefault("timers", [])
            return data
        return {"facts": [], "notes": [], "reminders": [], "history": [], "tasks": [], "timers": []}

    def save(self) -> None:
        self.path.write_text(json.dumps(self.data, indent=2) + "\n")

    def remember(self, fact: str) -> str:
        fact = fact.strip()
        if not fact:
            return "Nothing to store."
        self.data["facts"].append({"id": uuid.uuid4().hex[:8], "text": fact, "ts": time.time()})
        self.save()
        return f"Stored: {fact}"

    def forget(self, query: str) -> str:
        q = query.lower().strip()
        before = len(self.data["facts"])
        self.data["facts"] = [f for f in self.data["facts"] if q not in f["text"].lower()]
        self.save()
        removed = before - len(self.data["facts"])
        return f"Removed {removed} memor{'y' if removed == 1 else 'ies'}."

    def recall(self, query: str = "") -> str:
        facts = self.data["facts"]
        if query:
            q = query.lower()
            facts = [f for f in facts if q in f["text"].lower()]
        if not facts:
            return "I have nothing on file for that."
        return "\n".join(f"- {f['text']}" for f in facts[-20:])

    def add_note(self, title: str, body: str) -> str:
        self.data["notes"].append(
            {"id": uuid.uuid4().hex[:8], "title": title.strip(), "body": body.strip(), "ts": time.time()}
        )
        self.save()
        return f"Note saved: {title}"

    def list_notes(self) -> str:
        notes = self.data["notes"]
        if not notes:
            return "No notes yet."
        return "\n".join(f"- [{n['id']}] {n['title']}: {n['body'][:120]}" for n in notes[-20:])

    def add_task(self, text: str) -> dict[str, Any]:
        item = {
            "id": uuid.uuid4().hex[:8],
            "text": text.strip(),
            "created": time.time(),
            "done": False,
            "reminders_id": None,
            "reminders_sync_error": None,
        }
        self.data.setdefault("tasks", []).append(item)
        self.save()
        return item

    def pending_tasks(self) -> str:
        pending = [task for task in self.data.setdefault("tasks", []) if not task.get("done")]
        if not pending:
            return "No pending tasks."
        lines = []
        for task in pending:
            line = f"- [{task['id']}] {task['text']}"
            if task.get("reminders_sync_error"):
                line += " (Apple Reminders sync failed)"
            lines.append(line)
        return "\n".join(lines)

    def find_task(self, query: str) -> tuple[dict[str, Any] | None, str | None]:
        query = query.strip().lower()
        if not query:
            return None, "Which task should I complete?"
        pending = [task for task in self.data.setdefault("tasks", []) if not task.get("done")]
        matches = [task for task in pending if task["id"].lower() == query or query in task["text"].lower()]
        if not matches:
            return None, "I could not find a pending task matching that."
        if len(matches) > 1:
            return None, "More than one task matches; use its ID from the task list."
        return matches[0], None

    def complete_task(self, task_id: str) -> dict[str, Any]:
        for task in self.data.setdefault("tasks", []):
            if task["id"] == task_id:
                task["done"] = True
                task["completed"] = time.time()
                self.save()
                return task
        raise ValueError(f"Task not found: {task_id}")

    def set_task_reminders_sync(
        self, task_id: str, *, reminder_id: str | None = None, error: str | None = None
    ) -> None:
        for task in self.data.setdefault("tasks", []):
            if task["id"] == task_id:
                if reminder_id is not None:
                    task["reminders_id"] = reminder_id
                task["reminders_sync_error"] = error
                self.save()
                return
        raise ValueError(f"Task not found: {task_id}")

    def add_reminder(self, text: str, due_ts: float) -> str:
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
        item = {"id": uuid.uuid4().hex[:8], "text": text.strip(), "due": due_ts, "done": False}
        self.data["reminders"].append(item)
        self.save()
        return item

    def add_timer(self, text: str, due_ts: float) -> dict[str, Any]:
        item = {"id": uuid.uuid4().hex[:8], "text": text.strip(), "due": due_ts, "done": False}
        self.data.setdefault("timers", []).append(item)
        self.save()
        return item

    def pending_timers(self) -> str:
        pending = [timer for timer in self.data.setdefault("timers", []) if not timer.get("done")]
        if not pending:
            return "No active timers."
        return "\n".join(
            f"- [{timer['id']}] {timer['text']} (finishes {time.strftime('%H:%M:%S', time.localtime(timer['due']))})"
            for timer in pending
        )

    def due_timers(self) -> list[dict[str, Any]]:
        now = time.time()
        due = [r for r in self.data.get("timers", []) if not r.get("done") and r.get("due", 0) <= now]
        for r in due:
            r["done"] = True
        if due:
            self.save()
        return due

    def due_reminders(self) -> list[dict[str, Any]]:
        now = time.time()
        due = [r for r in self.data["reminders"] if not r.get("done") and r.get("due", 0) <= now]
        for r in due:
            r["done"] = True
        if due:
            self.save()
        return due

    def pending_reminders(self) -> str:
        pending = [r for r in self.data["reminders"] if not r.get("done")]
        if not pending:
            return "No pending reminders."
        lines = []
        for r in pending:
            when = time.strftime("%Y-%m-%d %H:%M", time.localtime(r["due"]))
            lines.append(f"- {r['text']} ({when})")
        return "\n".join(lines)

    def context_blurb(self) -> str:
        facts = [f["text"] for f in self.data["facts"][-12:]]
        if not facts:
            return "No stored user facts."
        return "Known facts:\n" + "\n".join(f"- {x}" for x in facts)

    def append_history(self, role: str, content: str) -> None:
        self.data["history"].append({"role": role, "content": content, "ts": time.time()})
        self.data["history"] = self.data["history"][-40:]
        self.save()

    def recent_history(self) -> list[dict[str, str]]:
        return [{"role": h["role"], "content": h["content"]} for h in self.data["history"][-16:]]
