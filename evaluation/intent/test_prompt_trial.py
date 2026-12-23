import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import MagicMock, patch
from evaluation.intent import prompt_trial as pt


class Trial(unittest.TestCase):
    def test_limit(self):
        api = MagicMock()
        with self.assertRaises(SystemExit):
            pt.classify(api,"4.1",{"text":"example","id":"1"},pt.LIMIT,io.StringIO())
        api.chat.completions.create.assert_not_called()

    def test_replay(self):
        with tempfile.TemporaryDirectory() as d, redirect_stdout(io.StringIO()), patch.object(
            pt,"LOG",Path(d)/"old"), patch.object(pt,"JOURNAL",Path(d)/"new"):
            import json
            pt.LOG.write_text("".join(json.dumps(dict(id=str(i),version="V1",usd=.00002,state="done"))+"\n" for i in range(537)))
            api = MagicMock()
            call = api.chat.completions.create
            result = call.return_value
            result.model = pt.MODEL
            result.usage.prompt_tokens = 150
            result.usage.prompt_tokens_details = None
            result.usage.completion_tokens = 2
            choice = MagicMock(finish_reason="stop")
            choice.message.content = "save"
            result.choices = [choice]
            pt.run(api)
            pt.run(api)
            self.assertEqual(call.call_count,531)
            self.assertEqual(len(pt.read(pt.JOURNAL)),531)
