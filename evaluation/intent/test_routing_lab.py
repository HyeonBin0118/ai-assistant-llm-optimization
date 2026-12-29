"""Run with python -m unittest evaluation.intent.test_routing_lab"""
import re
import unittest
from evaluation.intent.candidate import v59
from evaluation.intent.confirm_policy import Review
from evaluation.intent.routing_lab import (
    datasets, samples, final_set, grid, pairs, audit, clean, changed, v58, stats,
)


class Lab(unittest.TestCase):
    def setUp(self):
        self.extra = samples()+pairs()+audit()+list(grid())+final_set()
        self.all = datasets()+self.extra

    def test_no_overlap(self):
        key = lambda r: re.sub(r'[\W_]+','',clean(r['text']).casefold())
        self.assertFalse(set(map(key,datasets())) & set(map(key,self.extra)))
        self.assertEqual(len(self.extra),405)
        self.assertEqual(len({clean(x['text']) for x in self.extra}),405)

    def test_parity(self):
        for row in self.all:
            text = row['text']
            self.assertEqual(v59(text),v58(text),text)

    def test_variants(self):
        self.assertEqual(sum(changed(self.all,v59).values()),0)

    def test_report(self):
        self.assertEqual(stats(final_set(),v59),
                         dict(correct=43,defer=13,wrong_query=1,wrong_save=3))

    def test_invalid(self):
        for text in ['','\u200b','가'*513,'   ']:
            self.assertEqual(v59(text),'clarify')

    def test_questions(self):
        self.assertEqual(v59('택시비 7천원 썼어?'),'query')
        self.assertEqual(v59('택시비 7천원 썼어'),'save')
        self.assertEqual(v59('비타민 복용 등록해줄 수 있어?'),'save')

    def test_preview(self):
        for r in final_set():
            route,p = Review().start('a','b',r['text'],0)
            self.assertNotIn(route,('save','confirmed'))
            self.assertEqual(p is not None, v59(r['text'])=='save')

    def test_identity(self):
        policy = Review()
        _,p = policy.start('a','b','영양제 사기',0)
        self.assertEqual(policy.decide('a','c',p,1,confirmed=True),'reject')
        self.assertEqual(policy.decide('c','b',p,1,confirmed=True),'reject')
        self.assertEqual(policy.decide('a','b',p,300,confirmed=True),'confirmed')
        self.assertEqual(policy.decide('a','b',p,300,confirmed=True),'reject')

    def test_replaced(self):
        policy = Review()
        _,p = policy.start('a','b','영양제 사기',0)
        policy.start('a','b','영양제 사기',0)
        self.assertEqual(policy.decide('a','b',p,1,confirmed=True),'reject')

    def test_expiration_and_cancel(self):
        for t,ok in [(-1,True),(301,True),(30,False),(30,'yes')]:
            policy = Review()
            _,p = policy.start('a','b','영양제 사기',0)
            self.assertEqual(policy.decide('a','b',p,t,confirmed=ok),'reject')
            self.assertEqual(policy.decide('a','b',p,30,confirmed=True),'reject')
