"""V15. Comparison of referential phrases and self-contained requests."""
import re
from evaluation.intent.policy_lab import interaction, norm, corpus
from evaluation.intent.fresh_lab import ROWS, grade


def target(t):
    y=interaction(t,'narrow')
    if y not in ('preview','direct'):
        return y
    s=norm(t)
    if re.match(r'^(?:조금전(?:거|것)|거기다|여기다|거기에|여기에|(?:위|아래)와|(?:아까|저번|지난번)(?:내역|기록)?처럼)',s):
        return 'clarify'
    return y


def cases():
    for prefix in ('조금 전 거 다시','거기다','여기에','아래와 똑같이','아까처럼','지난번 기록처럼'):
        for ending in ('등록해줘','적어줘','메모해줘'):
            yield prefix+' '+ending,'clarify'
            yield prefix+' 다음 주 화요일 수영 '+ending,'preview'


def refined(t):
    if target(t)=='clarify' and interaction(t,'narrow')=='preview':
        if re.search(r'(?:월|화|수|목|금|토|일)요일[가-힣]{2,}(?:등록해줘|적어줘|메모해줘)$',norm(t)):
            return 'preview'
    return target(t)


def run():
    for fn in (lambda t: interaction(t,'narrow'),target,refined):
        print(grade(fn),sum(fn(t)==y for t,y in cases()),
              sum(fn(r['text'])!=interaction(r['text'],'narrow') for r in corpus()))


if __name__=='__main__':
    run()
