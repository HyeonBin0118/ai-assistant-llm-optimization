import unittest
from evaluation.intent.policy_lab import corpus,score,v7,interaction
from evaluation.intent.mode_lab import scenarios,reply
from evaluation.intent.load_lab import Breaker
from evaluation.intent.transaction_lab import run
from evaluation.intent.target_lab import refined,cases
from evaluation.intent.fresh_lab import grade


class Checks(unittest.TestCase):
    def test_policy(self):
        rows=corpus()
        self.assertEqual(sum(x['old']!=x['intent'] for x in rows),17)
        self.assertEqual(score(rows,v7)['ok'],664)

    def test_pair(self):
        self.assertEqual(v7('내일 오후 3시에 회의 있어'),'save')
        self.assertEqual(v7('내일 오후 3시에 회의 있어?'),'query')
        self.assertEqual(v7('내일 오후 3시에 회의 등록해 줄 수 있어?'),'save')

    def test_cost(self):
        self.assertEqual(sum(interaction(x['text'],'narrow')=='direct' for x in corpus()),18)

    def test_modes(self):
        for t,m,ch,dup,want in scenarios():
            self.assertEqual(reply(t,'A','s',400,m,dup,ch),want)

    def test_recovery(self):
        b=Breaker()
        def fail():
            raise TimeoutError()
        for _ in range(3):
            self.assertEqual(b.invoke(fail,lambda:0),'unavailable')
        self.assertEqual(b.invoke(lambda:'query',lambda:.24),'unavailable')
        self.assertEqual(b.calls,3)
        self.assertEqual(b.invoke(lambda:'query',lambda:.25),'query')
        self.assertEqual(b.invoke(lambda:'preview',lambda:.26),'preview')
        self.assertEqual(b.calls,5)

    def test_bad_output(self):
        self.assertEqual(Breaker().invoke(lambda:'save'),'unavailable')

    def test_rollback(self):
        run()

    def test_stress(self):
        self.assertEqual(grade(refined),dict(ok=43,defer=5))
        for t,want in cases():
            self.assertEqual(refined(t),want)
