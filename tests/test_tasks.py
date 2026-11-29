import json
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from jarvis.agent import Agent
from jarvis.memory import Memory
from jarvis.tools import ToolBelt


class TaskTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        data_dir = Path(self.temp_dir.name)
        self.data_dir_patcher = patch("jarvis.memory.DATA_DIR", data_dir)
        self.data_dir_patcher.start()
        self.addCleanup(self.data_dir_patcher.stop)
        self.memory = Memory()
        self.tools = ToolBelt(self.memory)
        self.agent = Agent({"wake_words": []}, self.memory, None, self.tools)

    def test_tasks_persist_and_old_memory_files_migrate(self):
        self.memory.path.write_text(json.dumps({"facts": [], "notes": [], "reminders": [], "history": []}))
        reloaded = Memory()
        self.assertEqual(reloaded.data["tasks"], [])

        task = reloaded.add_task("Prepare the report")
        self.assertEqual(Memory().data["tasks"][0]["id"], task["id"])

    def test_task_intents_cover_add_list_and_complete(self):
        self.assertEqual(
            self.agent._fast_intent("add task to prepare the report"),
            ("add_task", {"text": "prepare the report"}),
        )
        self.assertEqual(self.agent._fast_intent("show my tasks"), ("list_tasks", {}))
        self.assertEqual(
            self.agent._fast_intent("mark task report done"),
            ("complete_task", {"query": "report"}),
        )

    def test_timer_intents_cover_creation_and_listing(self):
        self.assertEqual(
            self.agent._fast_intent("set a timer for 5 minutes to check the oven"),
            ("timer", {"text": "check the oven", "when": "in 5 minutes"}),
        )
        self.assertEqual(self.agent._fast_intent("list timers"), ("list_timers", {}))

    def test_timers_persist_and_expire_once(self):
        timer = self.memory.add_timer("test timer", 0)
        self.assertIn(timer["id"], self.memory.pending_timers())
        self.assertEqual(self.memory.due_timers()[0]["id"], timer["id"])
        self.assertEqual(self.memory.due_timers(), [])
        self.assertIn("No active timers", self.memory.pending_timers())

    def test_timer_tool_saves_and_lists_countdown(self):
        response = self.tools.timer({"text": "check the oven", "when": "in 5 minutes"})
        timer = self.memory.data["timers"][0]
        self.assertIn("Timer set for", response)
        self.assertEqual(timer["text"], "check the oven")
        self.assertGreater(timer["due"], time.time())
        self.assertIn(timer["id"], self.tools.list_timers({}))

    def test_add_task_saves_locally_and_sends_text_as_an_argument(self):
        result = subprocess.CompletedProcess([], 0, stdout="reminder-123\n", stderr="")
        with patch("jarvis.tools.shutil.which", return_value="/usr/bin/osascript"):
            with patch("jarvis.tools.subprocess.run", return_value=result) as run:
                response = self.tools.add_task({"text": 'Review "the report"'})

        task = self.memory.data["tasks"][0]
        self.assertEqual(task["reminders_id"], "reminder-123")
        self.assertIn("saved locally and in Apple Reminders", response)
        self.assertEqual(run.call_args.args[0][-1], 'Review "the report"')

    def test_reminders_failure_keeps_task_and_reports_sync_error(self):
        failure = subprocess.CalledProcessError(1, ["osascript"], stderr="Not authorized")
        with patch("jarvis.tools.shutil.which", return_value="/usr/bin/osascript"):
            with patch("jarvis.tools.subprocess.run", side_effect=failure):
                response = self.tools.add_task({"text": "Call the dentist"})

        self.assertEqual(len(self.memory.data["tasks"]), 1)
        self.assertIn("saved locally", response)
        self.assertIn("Not authorized", response)

    def test_completion_updates_local_task_and_reminders(self):
        task = self.memory.add_task("Send the invoice")
        self.memory.set_task_reminders_sync(task["id"], reminder_id="reminder-456")
        with patch("jarvis.tools.shutil.which", return_value="/usr/bin/osascript"):
            with patch("jarvis.tools.subprocess.run") as run:
                response = self.tools.complete_task({"query": "invoice"})

        self.assertTrue(task["done"])
        self.assertEqual(run.call_args.args[0][-1], "reminder-456")
        self.assertIn("Task completed", response)


if __name__ == "__main__":
    unittest.main()
