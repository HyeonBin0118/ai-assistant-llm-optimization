"""Post-freeze challenge, including legitimate uses of edit words."""
import unittest
from collections import Counter

from evaluation.intent.review_route import screen, ScreenedReview, v59, contextual, ContextualReview
from evaluation.intent.routing_lab import baseline, stats, samples, audit, final_set, datasets, pairs, grid, clean

CASES = {
    'save': [
        '엄마 대신 주민센터 가기', '스마트폰 액정 교체하기', '십 분 뒤에 가습기 끄라고 알려줘',
        '12분 후 냄비 확인하라고 알려 주세요', '칠판 지우개 사기', '금요일 미술관 일정 기록해줄래',
        '비행편 어디서 예약할지 알아보기', '차량 정비소 열 시 방문 메모해줘',
        '새벽에 편의점 4200원 썼어', '택배 상자를 창고로 옮겨 놓기',
        '화요일 5시 안과 진료 등록해 줄 수 있어요?', '퇴근 후 밥솥 씻어야지'],
    'query': [
        '작년에 동생 대신 결제한 게 얼마야', '휴가 날짜 앞당겨졌어?',
        '지난주 청소 기록 어디서 볼 수 있지', '적금 만기일 알려줘', '차량 수리비 얼마 나왔어',
        '어제 물리치료 받았더라?', '이번 주에 발표 준비 일정 있어?', '한 시간 뒤에 무슨 약속 있는지 알려줘',
        '지난주에 충전기 구입했나요?', '내일 병원 가는 날 맞지?', '사 둔 책 목록 좀', '올해 통신비 합계 보여줘'],
    'clarify': [
        '아래 것을 한 번 더 추가해줘', '세 번째 항목 기록해줘', '맨 위 걸로 등록해줘',
        '기존 세미나 일정을 하루 미뤄줘', '오늘 당직 대신 내일 당직 등록해줘',
        '연말 모임 기록을 지워줘', '내일 저녁 생일 파티 있어', '지난번 걸 그대로 추가해줘',
        '아까 말한 내용 그대로 저장해줘', '그 자료 다시 기록해줘', '저번 거 말고', '일정 전체 취소 부탁'],
}
ROWS = [dict(text=t,intent=y) for y,items in CASES.items() for t in items]


class TestReview(unittest.TestCase):
    def test_distinct(self):
        base = datasets()+samples()+pairs()+list(grid())+audit()+final_set()
        self.assertFalse(set(clean(r['text']) for r in base)&set(clean(r['text']) for r in ROWS))
        self.assertEqual(len(set(clean(r['text']) for r in ROWS)),36)

    def test_cancel(self):
        c = ScreenedReview()
        _,p = c.start('a','s','서점 가기',0)
        c.start('a','s','방금 거 삭제해줘',1)
        self.assertEqual(c.decide('a','s',p,2,confirmed=True),'reject')

    def test_preview_only(self):
        c = ScreenedReview()
        for r in ROWS:
            route,p = c.start('a','s',r['text'],10)
            self.assertTrue(route in {'preview','query','clarify','defer'})
            self.assertEqual(route=='preview',p is not None)


    def test_explicit_opt_in(self):
        c = ContextualReview()
        route,p = c.start('a','s','엄마 대신 주민센터 가기',10)
        self.assertEqual(route,'preview')
        self.assertEqual(c.decide('a','s',p,11,confirmed=False),'reject')
        self.assertEqual(c.decide('a','s',p,11,confirmed=True),'reject')




UNSEEN = {
    'save': ['유리컵 두 개 9000원 결제했어','내일 지하철 파업인지 알아보기','아빠 대신 등기 받기',
             '세 시간 뒤에 환기하라고 알려줘','내일 밤 테니스 강습 일정 추가해줄 수 있어?',
             '아침에 수영장 들러서 사물함 비우기','롯데마트에서 주방세제 4800원',
             '9월에 면허 갱신해야 함','대리님께 서류 전달하기','오늘 도서 대여료 이천원 썼어'],
    'query': ['작년 이맘때 산 게 뭐야','주말 세차 일정 있어?','교재비 얼마였더라',
              '이달 약속 목록 보여줘','요새 택시 제일 많이 탄 날 알려줘','회사에서 마지막으로 밥 산 게 며칠이야',
              '어제 반납 예정이던 거 끝냈나?','다음 주에 처리할 건 몇 개야','현금으로 낸 비용만 찾아줄래',
              '한 달 전에 저장한 메모 알려줘'],
    'clarify': ['세미나 예약을 취소하고 회식 일정 추가','아까 말한 거 한 번 더 넣어줘',
                '저걸 메모해 줘','수요일 오전에 강습 있어','한 칸 위를 메모해줘',
                '프로젝트 마감일 사흘 늦춰 줘','다음달 3일로 수정해줘','이미 했던 대로 저장해줘',
                '마지막 걸로 추가해 줘','아까 그 결제 내역 지워줘'],
}
FRESH = [dict(text=t,intent=y) for y,items in UNSEEN.items() for t in items]


class FinalChecks(unittest.TestCase):
    def test_all_new(self):
        from evaluation.intent.routing_lab import changed
        old = datasets()
        new = samples()+pairs()+list(grid())+audit()+final_set()+ROWS+FRESH
        self.assertEqual(len(set(clean(r['text']) for r in new)),471)
        self.assertFalse(set(clean(r['text']) for r in old)&set(clean(r['text']) for r in new))
        self.assertFalse(any(changed(old+new,contextual).values()))

    def test_report_and_confirmation(self):
        self.assertEqual(stats(FRESH,contextual), dict(correct=26,defer=2,wrong_save=2))
        c = ContextualReview()
        previews = 0
        for r in FRESH:
            route,p = c.start('a','s',r['text'],1)
            self.assertNotIn(route, ('save','confirmed'))
            if route=='preview':
                previews += 1
                self.assertEqual(c.decide('a','s',p,2),'reject')
        self.assertEqual(previews,11)


if __name__ == '__main__':
    for group in (ROWS,FRESH):
        for fn in (baseline,v59,screen,contextual):
            print(len(group),fn.__name__,stats(group,fn),Counter((r['intent'],fn(r['text'])) for r in group))
    unittest.main()
