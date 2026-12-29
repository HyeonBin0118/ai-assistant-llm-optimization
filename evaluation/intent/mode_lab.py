"""V9. Trusted application state only. Explicit preview, never writes."""
from dataclasses import dataclass, replace
from collections import Counter
from evaluation.intent.policy_lab import is_statement, interaction, corpus, norm, v7, burden


@dataclass(frozen=True)
class Mode:
    owner: str
    session: str
    action: str
    at: int
    confirmed: bool = True
    topic: str = 'schedule'


def reply(t, owner, session, now, last=None, duplicate=False, channel='text'):
    if not owner or not session or not t.strip() or len(t)>512:
        return 'clarify'
    if not is_statement(t):
        return interaction(t,'narrow')
    if duplicate:
        return 'clarify'
    valid = (last and last.owner==owner and last.session==session and
             last.topic=='schedule' and last.confirmed and 0<=now-last.at<=300)
    if valid and last.action=='query':
        return 'query'
    if valid and last.action=='save':
        return 'preview'
    return 'preview' if channel=='text' else 'clarify'


def scenarios():
    good=Mode('A','s','query',100)
    for t in ('내일 오후 3시에 회의 있어','이번 주 수요일에 발표 있어요','이번 주말 캠핑 있어',
              '다음 달 초에 정기 점검 있어요','토요일에 이사 있어','월요일 낮에 진료 있어'):
        for mode,expected in [(good,'query'),(replace(good,action='save'),'preview'),
                              (None,'clarify'),(replace(good,at=99),'clarify'),
                              (replace(good,at=401),'clarify'),(replace(good,owner='B'),'clarify'),
                              (replace(good,session='z'),'clarify'),(replace(good,confirmed=False),'clarify'),
                              (replace(good,topic='expense'),'clarify')]:
            yield t,mode,'voice',False,expected
        yield t,good,'voice',True,'clarify'
        yield t,None,'text',False,'preview'
        yield t+'?',replace(good,action='save'),'text',False,'query'


def run():
    cases=list(scenarios())
    for name in ('text','isolated','state'):
        c=Counter()
        for t,m,ch,dup,want in cases:
            pred=(interaction(t,'narrow') if name=='text' else
                  reply(t,'A','s',400,m if name=='state' else None,dup,ch))
            c[want, pred]+=1
        print(name,c, sum(v for (a,b),v in c.items() if a==b))
    print('narrow',burden(corpus(),'narrow'))


if __name__=='__main__':
    run()
