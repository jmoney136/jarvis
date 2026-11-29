import unittest

from jarvis.agent import Agent
from jarvis.tools import ToolBelt


class FastIntentTests(unittest.TestCase):
    def setUp(self):
        self.agent = Agent({"wake_words": []}, None, None, None)

    def test_unmatched_text_does_not_break_intent_detection(self):
        self.assertIsNone(self.agent._fast_intent("Tell me something interesting."))

    def test_calculate_command_keeps_expression(self):
        self.assertEqual(
            self.agent._fast_intent("calculate 12 * 8 + 3"),
            ("calculator", {"expr": "12 * 8 + 3"}),
        )

    def test_bare_expression_supports_negative_numbers(self):
        self.assertEqual(
            self.agent._fast_intent("-12 + 3"),
            ("calculator", {"expr": "-12 + 3"}),
        )

    def test_note_accepts_whitespace_separator(self):
        self.assertEqual(
            self.agent._fast_intent("note buy oat milk"),
            ("add_note", {"title": "buy oat milk", "body": "buy oat milk"}),
        )

    def test_calculator_tool_evaluates_expression(self):
        self.assertEqual(ToolBelt(None).calculator({"expr": "12 * 8 + 3"}), "99")


if __name__ == "__main__":
    unittest.main()
