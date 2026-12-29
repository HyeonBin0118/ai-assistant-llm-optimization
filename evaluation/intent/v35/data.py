"""Synthetic target domain. Split by wording family before expanding the templates."""
import csv, re, random, itertools
from pathlib import Path
ROOT=Path(__file__).parent
LABELS=['save','query','ask']
def norm(s):
    return re.sub(r'\d+', '0',re.sub(r'[\s.,!，。]+','',s.lower().replace('？','?')))
def split_lines(s):
    return s.strip().split('|')

# Supply an independent evaluation set as a UTF-8 TSV with columns text and truth.
# The original evaluation includes personal examples and stays local.
VALID=[
"""다음 주 금요일 오전 9시에 졸업사진 촬영|모레 저녁 여덟 시 외식 기록해 둬|토요일 오후 4시 꽃 사러 가자|내일 오전 여섯 시 기상|이번 주 화요일 18시 영어 과외|수요일 아침 7시 공항 가기|이틀 뒤 오후 세 시 새 안경 찾기|오늘 밤 10시 생일 축하 전화|다음 주 월요일 13:30 부서 회의|금요일 오전 열 시에 머리 자르기로 함""",
"""내일 어떤 약속 잡혀 있지|이번 주에 비어 있는 날 보여 줘|다음 회의는 며칠이지|이번 주 금요일 수업 있었나?|점심때 예정된 일 알려 줘|내일 오전 스케줄 정리해서 보여줘|다음 면담 언제였더라|토요일 오후 4시에 꽃 사러 가기로 했나?|내일 첫 일정은 몇 시니|모레도 약속 있나""",
"""모레 서류 접수|오늘 4시 PT|화요일 오후 세 시|아까 말한 거 등록 좀|내일 외식 없던 걸로 해줘|오전 8시에 커피 사기|금요일 오전 중으로 예약|취소할게|월요일 오후 세 시 수업 일정 변경할게|내일 약속 있어"""
]
def listed(groups):
    return [(x,i) for i,group in enumerate(groups) for x in split_lines(group)]
def data():
    with open(ROOT/'evaluation.tsv',encoding='utf-8-sig') as inp:
        test=[(row['text'],LABELS.index(row['truth'])) for row in csv.DictReader(inp,delimiter='\t')]
    dev=listed(VALID)
    used={norm(x) for x,_ in test+dev}
    assert len(used)==len(test)+len(dev)
    def unique(rows):
        out=[]
        for x,y in rows:
            if norm(x) not in used:
                used.add(norm(x));out.append((x,y))
        return out
    def read(name,sep):
        with open(ROOT.parent/name,encoding='utf-8-sig') as f:return list(csv.DictReader(f,delimiter=sep))
    source=unique([(r['text'],LABELS.index(r['intent'])) for r in read('cases.csv',',')]+
      [(r['text'],LABELS.index(r['intent'].replace('clarify','ask'))) for r in read('routing_ko.tsv','\t') if r['split']=='dev'])
    dims=[split_lines(x) for x in ['오늘|내일|낼|모레|이번 주 금요일|월요일|화요일|다음 주 수요일|토요일|일요일|담주 금요일|2일 후|5일 뒤|2월 8일|다음주 월요일|목요일',
    '오전 9시|오후 5시|오후 세 시|아침 일곱 시|저녁 7시|오전 열 시|오후 두시 반|오후 3시 반|오전 10시 30분|밤 아홉 시|14:30|18시|오후 1시|오전 8시|저녁 여섯 시|15:00',
    '병원 진료|치과|마트 장보기|면접 연습|운동|팀 회의|고객 상담|발표|친구 만나기|미용실|식사 약속|독서|스터디|세차|택배 보내기|포트폴리오 검토|코딩 테스트|카페 가기|장비 대여|은행 방문|약속|동아리 모임|가족 행사|수업|미팅|세미나|축구|치과 예약',
    '한 시|두 시|3시|네 시|다섯 시|8시 반|10시|열한 시']]
    templates=[
    '{d} {t} {a}|{d} {t}에 {a}|{d} {t} {a} 있어|{d} {t}에 {a} 잡아줘|{d} {t} {a} 등록해줘|{d} {t}에 {a} 일정 추가|{d} {t} {a} 가야 돼|{d} {t} {a} 기록해 줘|{d} {t} {a} 10분 전 알림|{d} {t}에 {a} 하기로 했어|{d} {t} {a} 잊지 않게 알려줘|{d} {t} {a} 저장|{d} {t}에 {a} 예정|{d} {t}에 {a} 있음',
    '{d} {t} {a}?|{d} {t} {a} 있어?|{d} {t}에 {a} 있나요|{d} {a} 몇 시야|{d} {a} 언제야|{d} 일정 보여줘|{d} 일정 뭐 있어|{d} {a} 찾아줘|{d} {t} 뭐 하기로 했지|{d} {t} 스케줄 알려줘|{d} {a} 언제인지 알려줘|{d} 남은 약속 조회|{d} {a} 있는지 확인해 줘|{d} {a} 예약했나|{d} {t} 빈 시간 있어?|{d} {a} 목록|{d} 뭐 있더라|{d} {a} 맞지?',
    '{d} {h} {a}|{d} {h}에 {a} 있어|{d} {a}|{d} {a} 잡아 줘|{t} {a}|{d} {t}|{d} {t} {a} 취소|{d} {t} {a} 삭제해 줘|{d} {t} {a} 등록하지 마|{d} {t} {a} 시간 바꿔 줘|{d} {t} {a} 말고|{d} {t} 그거 잡아줘|{d} {a} 있어|{d} {h} {a} 등록|{d} {t} {a} 안 해|{d} {t} {a} 연기해줘|{d} 오전에 {a}|{d} {a} 지워줘|{d} {a} 할까 말까|{d} {h} {a} 일정 추가|{d} {t} {a} 안 갈래']
    rng=random.Random(35)
    rows=[]
    for i,g in enumerate(templates):
        for template in split_lines(g):
            for _ in range(140):
                rows.append((template.format(**dict(zip('dtah',[rng.choice(l) for l in dims]))),i))
    rng.shuffle(rows)
    target=unique(rows)
    return source,target,dev,test
