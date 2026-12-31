"""Offline tests only. No live network or personal credentials."""
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import MagicMock, patch

from evaluation.intent import compare_cost as bench


class CostTests(unittest.TestCase):
    def test_budget(self):
        client = MagicMock()
        m = bench.Meter(client, bench.USD_LIMIT)
        m.count = 0
        with self.assertRaises(SystemExit):
            m.create(model=bench.MODEL, messages=[], max_tokens=8)
        client.chat.completions.create.assert_not_called()
        self.assertAlmostEqual(bench.usd(100, 2), 0.0000162)

    def test_fake_run_and_restart(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(
            bench, 'LOG', Path(folder) / 'test.jsonl'
        ), patch('openai.OpenAI') as factory, patch('socket.getaddrinfo'), patch(
            'getpass.getpass', return_value='test'
        ), redirect_stdout(io.StringIO()):
            call = factory.return_value.chat.completions.create
            reply = call.return_value
            reply.usage.prompt_tokens = 103
            reply.usage.completion_tokens = 2
            reply.usage.prompt_tokens_details = None
            reply.model = bench.MODEL
            choice = MagicMock(finish_reason='stop')
            choice.message.content = 'query'
            reply.choices = [choice]
            rows = bench.datasets()
            bench.compare(rows, live=True)
            self.assertEqual(call.call_count, 537)
            bench.compare(rows, live=True)
            self.assertEqual(call.call_count, 537)
            self.assertNotIn(rows[0]['text'], bench.LOG.read_text(encoding='utf8'))


if __name__ == "__main__":
    unittest.main()
