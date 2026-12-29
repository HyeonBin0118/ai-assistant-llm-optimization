"""V7-9. Offline experiments only. No database writes, no external calls."""
import re
import unicodedata
from collections import Counter
from difflib import SequenceMatcher
from evaluation.intent.routing_lab import datasets, samples, pairs, audit, grid, final_set, baseline
from evaluation.intent.test_review_route import ROWS, FRESH
from evaluation.intent.review_route import contextual
from evaluation.intent.evaluate import v2, v3

# Manually reviewed labels, independent of rule predictions. Exact text keys.
NOTES = """목요일 7시 미팅 있어
오늘 마감인 일이 있어요
다음 주 3시 동아리 있어
내일 계약 연장 있어요
내일 11시 자동차 검사 있어
다음 달 말에 결혼식 있어요
오늘 오후에 상담 있어
금요일 밤에 독서 모임 있어요
수요일 두 시에 강연 있어
화요일 7시 러닝 있어
다음 주 화상면접 있어요
내일 밤 영화 있어요
주말에 야시장 있어
금요일에 학과 모임 있어
저녁에 회사 회식 있어요
내일 저녁 생일 파티 있어
수요일 오전에 강습 있어""".splitlines()


def norm(t):
    return ''.join(unicodedata.normalize('NFKC',t).split()).rstrip('!.')


def corpus():
    rows = datasets()+samples()+pairs()+audit()+list(grid())+final_set()+ROWS+FRESH
    if len(rows)!=831 or len({norm(r['text']) for r in rows})!=831:
        raise ValueError('Check input size or repeated text')
    if not set(NOTES) <= {r['text'] for r in rows}:
        raise ValueError('Review text keys changed')
    return [dict(r, old=r['intent'],intent='save' if r['text'] in NOTES else r['intent']) for r in rows]


def near(rows):
    values = [norm(r['text']) for r in rows]
    for i,a in enumerate(values):
        for j in range(i):
            b = values[j]
            if min(len(a),len(b))*2 >= .90*(len(a)+len(b)):
                match = SequenceMatcher(None,a,b,autojunk=False)
                if match.quick_ratio()>=.90 and match.ratio()>=.90:
                    yield (i,j)


def is_statement(t):
    s=norm(t)
    return bool(re.search(r'있어(?:요)?$',s) and
                re.search(r'오늘|내일|모레|요일|주|일에|월|다음달|저녁|아침|주말|담주|낼|시|오후|오전|밤',s) and
                not re.search(r'얼마|몇|뭐|어떤|누구|언제|어디|무슨|있을|남아|비어|가능|취소|삭제|지워|[?]|말고|하지|바꿔|다시|등록해|추가해',s))


def v7(t):
    s=norm(t)
    if not s or len(t)>512:
        return 'clarify'
    if is_statement(t):
        return 'save'
    if re.search(r'말고.+(?:보여줄래|보여줘|알려줘)$',s) and not re.search(r'삭제|취소|지워|등록|저장|수정',s):
        return 'query'
    return contextual(t)


def score(rows,fn,key='intent'):
    return Counter('ok' if y==r[key] else y for r in rows for y in [fn(r['text'])])


def interaction(t,method='explicit'):
    if v7(t)!='save':
        return v7(t)
    if method=='all':
        return 'preview'
    if method=='none':
        return 'direct'
    s=norm(t)
    if method=='explicit' and re.search(r'그대로|대로|다시|반복|위|아래|저거|그거|이거|번째|취소|지워|삭제|바꿔',s):
        return 'clarify'
    if method=='narrow' and re.search(r'한칸(?:위|아래)|했던대로|위와같이|그대로|번째',s):
        return 'clarify'
    if method=='narrow' and re.search(r'취소|예정|가정|예산|만약|예시|아니|환불|대신|말고|한도|내일|매주',s):
        return 'preview'
    # An explicit expense note is eligible for simulated quick entry only.
    if re.search(r'^.{2,}\d[\d,]*원(?:결제|지출|썼어|냄|결제했어|냈음)$',s):
        return 'direct'
    return 'preview'


def burden(rows,method):
    return Counter((interaction(r['text'],method),r['intent']) for r in rows)


def run():
    rows=corpus()
    print(Counter((r['old'],r['intent']) for r in rows))
    similar=list(near(rows))
    print('similar pairs, divergent old and revised',len(similar),
          *[sum(rows[i][k]!=rows[j][k] for i,j in similar) for k in ('old','intent')])
    for f in (v2,v3,baseline,contextual,v7):
        print(f.__name__,score(rows,f,'old'),score(rows,f))
    for method in ('all','none','explicit'):
        print(method,burden(rows,method))


if __name__=='__main__':
    run()
