"""Regression checks only; these are not held-out performance measurements."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from app.decision import inspect_save
for text,code in [
    ('내일 5시 과외','period'),('오후 7시 회의','date'),('모레 운동','time'),
    ('다음 주 수요일 오전 아홉 시에','title'),('4월 31일 오후 두 시 모임','invalid_date'),
    ('오늘 18:90 귀가','invalid_time'),('오늘 14:30 식사','candidate'),
    ('오늘 오후 4시 회의 지우고 다시 알려줘','review'),
    ('사흘 뒤 오전 9시 30분 발표 10분 전에 알려줘','candidate'),
    ('내일 오후 세 시 영화 보기','candidate'),('내일 07:05 아침식사','candidate'),
    ('내일 정오 점심 식사','candidate'),('내일 오후 두 시 또는 오후 네 시 미팅','times'),
    ('내일 또는 모레 오후 한 시 회의','dates')]:
    assert inspect_save(text,'save')['code']==code,(text,code,inspect_save(text,'save'))
    for pred in ['query','ask']:
        assert inspect_save(text,pred)['action']==pred
print("42 validation checks passed")
