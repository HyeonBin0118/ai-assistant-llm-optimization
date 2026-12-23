import unittest
from unittest.mock import MagicMock

from openai import OpenAIError

from app.services.hybrid_intent import resolve, rule_intent


class HybridTests(unittest.TestCase):
    def test_direct_does_not_call_model(self):
        client = MagicMock()
        for text, label in [
            ("오후 5시 과외 한 시간 전에 알려줘", "save"),
            ("오후 5시 과외 언제야?", "query"),
            ("청소 할 일 추가해줄래?", "save"),
            ("내일 일정 삭제해 줘", "clarify"),
            (" ", "clarify"),
            ("가" * 513, "clarify"),
        ]:
            self.assertEqual(resolve(text, client), label, text)
        client.with_options.assert_not_called()

    def test_unknown_without_client(self):
        self.assertIsNone(rule_intent("토요일 미팅"))
        self.assertEqual(resolve("토요일 미팅"), "clarify")

    def test_only_valid_model_responses(self):
        for label in ["query", "save", "clarify", "save please", None, ""]:
            client = MagicMock()
            create = client.with_options.return_value.chat.completions.create
            choice = MagicMock(finish_reason="stop")
            choice.message.content = label
            create.return_value.choices = [choice]
            result = resolve("토요일 미팅", client)
            self.assertEqual(result, label if label in ("save", "query") else "clarify")
            create.assert_called_once()

    def test_failed_or_partial_response(self):
        client = MagicMock()
        create = client.with_options.return_value.chat.completions.create
        create.return_value.choices = []
        self.assertEqual(resolve("토요일 미팅", client), "clarify")
        choice = MagicMock(finish_reason="length")
        choice.message.content = "save"
        create.return_value.choices = [choice]
        self.assertEqual(resolve("토요일 미팅", client), "clarify")
        create.side_effect = OpenAIError("offline test")
        self.assertEqual(resolve("토요일 미팅", client), "clarify")
