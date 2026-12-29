from dataclasses import replace
import unittest
from evaluation.intent.context_policy import Turn,suggest


class TestContext(unittest.TestCase):
    base=Turn("A","s","schedule",900,"save",True,True)

    def route(self,last,text="내일 3시에 회의 있어",duplicate=False):
        return suggest(text,"A","s","schedule",1000,last,duplicate)

    def test_matched_pairs(self):
        for text in ("내일 3시에 회의 있어","목요일 7시 미팅 있어","다음 주에 검진 있어요"):
            with self.subTest(text=text):
                self.assertEqual(self.route(self.base,text),"propose_save")
                self.assertEqual(self.route(replace(self.base,intent="query"),text),"query")
                self.assertEqual(self.route(None,text),"clarify")

    def test_isolation_and_validity(self):
        for change in [dict(owner="B"),dict(session="other"),dict(topic="expense"),
                       dict(at=699),dict(at=1001),dict(confirmed=False),dict(batch_mode=False),
                       dict(intent="unknown")]:
            with self.subTest(change=change):
                self.assertEqual(self.route(replace(self.base,**change)),"clarify")
        self.assertEqual(self.route(replace(self.base,at=700)),"propose_save")
        self.assertEqual(self.route(self.base,duplicate=True),"clarify")

    def test_explicit_question(self):
        for text in ("내일 3시에 회의 있어?", "오늘 뭐 있어", "내일 무슨 일정 있어요"):
            self.assertEqual(self.route(self.base,text),"query")

    def test_no_inferred_write(self):
        self.assertEqual(self.route(None,"내일 3시 치과"),"defer")
        self.assertEqual(self.route(None,""),"clarify")
