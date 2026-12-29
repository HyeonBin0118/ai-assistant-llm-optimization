"""V36 experiment: never promote a non-save prediction to save. No calendar writes."""
import re
from datetime import date

DAY = re.compile(r'(?:다다음|다음|이번|담)?\s*주?\s*[월화수목금토일]요일|(?:이번|담|다음)\s*주\s*[월화수목금토일]욜|오늘|내일|낼|모레|글피|(?:\d+\s*일|하루|이틀|사흘|나흘|일주일)\s*(?:뒤|후)|(?<!\d)(?:\d{4}년\s*)?(\d{1,2})월\s*(\d{1,2})일')
NUM = '한 두 세 네 다섯 여섯 일곱 여덟 아홉 열 열한 열두'.split()
TIME = re.compile(r'(?<!\d)(?:(오전|오후|아침|저녁|낮|밤|새벽)\s*)?(?:(\d{1,2}):(\d{2})(?!\d)|(\d{1,2}|열한|열두|열|아홉|여덟|일곱|여섯|다섯|네|세|두|한)\s*시(?!간|작|험|청|설|장)(?:\s*(반|\d{1,2}\s*분)(?!\s*전))?|정오|자정)')
UNSAFE = re.compile(r'등록하지|하지\s*마|안\s*(?:할|해|갈)|취소|없던|말고|아니고|미루|미뤄|옮겨|바꿔|변경|수정(?!하기)|삭제|지워|지우|지울|지운|빼\s*줘|애매|쯤|아마|그거|그날|그때|거나|이나\s*[월화수목금토일]요일|한테\s*말해|보여\s*주고|알려\s*주고|다시\s*잡|[?？]|있나|맞지|있냐|있었|있을까|뭐야|있지|해놨|잡혀\s*있|없어|조회|반복|매주|매일')

def inspect_save(text, prediction):
    def ask(code, message):
        return dict(action='ask',code=code,message=message)
    if prediction != 'save':
        return dict(action=prediction,code='unchanged',message='등록 후보가 아니어서 모델 판단을 유지했어요.')
    s=re.sub(r'[,，.!。]+',' ',text).strip()
    if UNSAFE.search(s):
        return ask('review','변경·부정 표현이나 모호한 요청이 있어요. 새 일정을 등록하려는 건가요?')
    days=list(DAY.finditer(s))
    if not days:
        return ask('date','어느 날짜로 등록할까요?')
    if len(days)>1:
        return ask('dates','날짜가 여러 개예요. 어느 날로 할까요?')
    day=days[0]
    if day[1]:
        year=re.match(r'(\d{4})년',day[0])
        try:
            date(int(year[1]) if year else 2000,int(day[1]),int(day[2]))
        except ValueError:
            return ask('invalid_date','달력에 있는 날짜인지 확인해 주세요.')
    rest=DAY.sub(' ',s)
    times=list(TIME.finditer(rest))
    if not times:
        return ask('time','몇 시에 등록할까요?')
    if len(times)>1:
        return ask('times','시각을 한 개만 지정해 주세요.')
    t=times[0]
    period,hh,mm,num,mins=t.groups()
    if num or hh:
        hour=NUM.index(num)+1 if num in NUM else int(num or hh)
        minute=int(mm or (30 if mins=='반' else mins[:-1].strip() if mins else 0))
        if hour>23 or minute>59 or (period and not 1<=hour<=12):
            return ask('invalid_time','시각이 유효하지 않아요. 시간을 확인해 주세요.')
        if not period and not hh and 1<=hour<=12:
            return ask('period','오전인가요, 오후인가요?')
    elif period:
        return ask('invalid_time','시각을 한 가지 방식으로 말해 주세요.')
    rest=TIME.sub(' ',rest).strip()
    rest=re.sub(r'^(?:에\s*)+','',rest)
    rest=re.sub(r'\s*\d+\s*(?:분|시간)\s*전.*$','',rest)
    rest=re.sub(r'\s*(?:일정\s*)?(?:등록|추가|잡아|기록|저장)(?:해)?\s*(?:줘|주세요)?$','',rest).strip()
    if rest in ('','일정','약속 있어','있어','그것','그거','있어요') or not re.search('[가-힣a-zA-Z0-9]',rest):
        return ask('title','어떤 일정인가요?')
    return dict(action='save',code='candidate',message='날짜·시각·제목 표기가 있어요. 실제 저장은 하지 않아요.')
