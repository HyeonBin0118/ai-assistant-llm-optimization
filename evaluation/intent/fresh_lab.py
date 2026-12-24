"""V14. Post-freeze synthetic challenge. No effect on the original labels."""
from collections import Counter
from evaluation.intent.policy_lab import corpus, norm, interaction, contextual, v7
from evaluation.intent.mode_lab import reply
from evaluation.intent.offline_lab import fit, choose

CASES={
'save': [
'다음 달 둘째 주에 학부모 상담 있어','오늘 4시엔 피아노 수업 있어요','내일 열두 시에 거래처 방문 있어',
'일요일 조기 축구 모임 있어','모레 출국 전에 로밍 신청하기','이번 토요일에 계약서 작성 일정 등록해 줄래?',
'반려견 약 20분 후에 알려줘','회사 앞 카페 5700원 결제했어','방금 우체국에서 3,800원 썼어',
'주말 자전거 타이어 갈기','수업 자료를 언제 배포하는지 물어보기','외장하드 87000원 결제',
'9시까지 서명 받아야 함','오늘 전기차 충전비 11000원 지출','회사에 제출할 경력증명서 발급받기','내일 아침 이불 털어야겠다'],
'query': [
'다음 달 둘째 주에 학부모 상담 있어?','오늘 4시엔 피아노 수업 있어요？','내일 열두 시에 거래처 방문 있어?',
'일요일 조기 축구 모임 있어?','방금 우체국에서 3,800원 썼어?','편의점에서 지난주 얼마 썼지',
'지난달 항공권 말고 이번달 숙박 내역 보여줄래','제일 가까운 제출 기한 언제야','수요일 미팅 몇 시에 시작해',
'저번주에 내가 렌터카 예약했나','오늘 운동하러 가는 거 맞지','도서 반납일 좀 찾아 줘',
'아직 남은 생활비가 얼마야','저번달 영화 본 횟수 알려줘','내가 어제 사 둔게 뭐더라','한 주 동안 나간 구독료 합쳐 봐'],
'clarify': [
'다음 주 일정을 취소하고 이틀 뒤로 추가해줘','조금 전 거 다시 적어 줄래?','거기다 하나 더 넣어줘',
'저장하지 말고 일단 놔둬','기존 업무 일정 다 지워줘','통신비 기록 삭제하고 복구해줘',
'그거 어디에 저장한 거야','맨 위 항목을 세 번째로 옮겨줘','아래와 똑같이 메모해줘',
'오늘 강의 취소해 줘','금요일 행사 시간 변경해줘','다시 그걸로 해줘','이거 날짜만 바꿔 줘',
'지난번 내역처럼 기록해줘','아까처럼 똑같이 저장해 줘','이번 주 수요일쯤으로']
}
ROWS=[dict(text=t,intent=k) for k,values in CASES.items() for t in values]


def grade(fn):
    return Counter('ok' if ('save' if y in ('preview','direct') else y)==r['intent'] else y
                   for r in ROWS for y in [fn(r['text'])])


def run():
    assert len(set(norm(r['text']) for r in ROWS))==48
    assert not set(norm(r['text']) for r in ROWS)&set(norm(r['text']) for r in corpus())
    for fn in (contextual,v7,lambda t:interaction(t,'narrow')):
        print(grade(fn))
    classifier=fit()
    for mode in ('binary','both'):
        def predict(t):
            y=reply(t,'A','s',1)
            if y=='defer':
                return choose(classifier.predict_proba([t])[0,1],mode)
            return y
        print(mode,grade(predict))
    return [(r['text'],predict(r['text'])) for r in ROWS
            if predict(r['text'])!=r['intent'] and not (r['intent']=='save' and predict(r['text']) in ('preview','direct'))]


if __name__=='__main__':
    print(run())
