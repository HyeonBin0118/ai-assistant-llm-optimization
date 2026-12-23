"""Offline regression checks. Run from the repo root with unittest discover."""
import random
import unittest
from unittest.mock import patch

from app.services.rag_service import classify_intent
from loadtest import input_generator


class IntentTests(unittest.TestCase):
    def test_save(self):
        for text in (
            "내일 3시 회의, 10분 전에 알려줘",
            "내일 오전 10시 치과 예약돼있어",
            "금요일 팀 회의 오후 4시에 있어",
            "오늘 오후 1시 30분에 미팅 있어.",
            "수요일 9시 면접 한 시간 전에 알려 줘",
            "내일 회의 등록해 줘",
            "오늘 커피 4500원 결제",
            "오늘 총 3만원 썼어",
            "물 많이 마시기",
            "보고서 작성하기",
        ):
            with self.subTest(text=text):
                self.assertEqual(classify_intent(text), "save")

    def test_query(self):
        for text in (
            "내일 오후 3시에 뭐가 있어", "회의 1시간 전에 알려줘라고 했어?",
            "내일 회의 있어?", "내일 회의 있어", "내일 3시에 회의 있어?",
            "내일 3시에 뭐 있어", "내일 3시 일정 알려 줘",
            "내일 회의 몇 시야", "내일 3시 회의 언제야",
            "치과 예약돼있어?", "이번 달 커피값 얼마야", "지난주 지출 내역은?",
            "이번 달 총 지출", "오늘 할 일 보여줘", "이번 달 커피 몇 번 마셨어",
            "10분 전에 뭐 했어?", "내일 회의 10분 전에 알려줘라고 했어?",
        ):
            with self.subTest(text=text):
                self.assertEqual(classify_intent(text), "query")

    def test_schedule_generator(self):
        # The generator produces save requests only. This is not a query benchmark.
        with patch.object(input_generator, "random", random.Random(42)):
            for _ in range(1000):
                text = input_generator._generate_schedule()
                self.assertEqual(classify_intent(text), "save", text)
