"""V16 policy and reproducible offline preflight for /input. No API calls."""
from collections import Counter
import random
import re
import statistics
import time
from evaluation.intent.evaluate import v2
from evaluation.intent.policy_lab import norm, corpus
from evaluation.intent.target_lab import refined
from loadtest.input_generator import generate_random_input

QUERIES = ['이번 달 지출 어때?', '오늘 뭐 먹었어?', '이번 주 일정 알려줘', '커피값 얼마나 썼어?',
           '다음 주 바빠?', '이번 달 교통비 어때?', '오늘 할 일 뭐 있어?', '지난주 식비 알려줘',
           '이번 달 외식비 얼마야?', '다음 달 일정 있어?']


def v16(text):
    s = norm(text)
    if re.fullmatch(r'(?:(?:오늘|내일|모레|이번주|다음주|(?:월|화|수|목|금|토|일)요일)|(?:오전|오후|저녁)|\d{1,2}시(?:반)?|에)*일정(?:이)?있어(?:요)?', s):
        return 'clarify'
    return refined(text)


def route(fn,t):
    y=fn(t)
    return 'save' if y in ('preview','direct') else y


def compare(rows,fn):
    times=[]
    for _ in range(7):
        start=time.perf_counter_ns()
        labels=[route(fn,t) for t,_ in rows]
        times.append((time.perf_counter_ns()-start)/len(rows)/1000)
    print(fn.__name__,round(statistics.median(times),2),'us',
          Counter((y,p) for (_,y),p in zip(rows,labels)))


def main():
    random.seed(42)
    saves=[(generate_random_input(),'save') for _ in range(2000)]
    queries=[(t,'query') for t in QUERIES]*100
    for rows in (saves,saves+queries):
        print(len(rows),len(set(t for t,_ in rows)))
        for fn in (v2,v16):
            compare(rows,fn)
    print('unresolved queries',[(t,v16(t)) for t in QUERIES if v16(t)!='query'])
    print('regression changes',sum(v16(r['text'])!=refined(r['text']) for r in corpus()))
    for t,y in [('오늘 일정 있어','clarify'),('오늘 오후 3시에 일정 있어','clarify'),
                ('오늘 일정 있어?','query'),('오늘 무슨 일정 있어','query'),
                ('내일 오후 3시에 회의 있어','preview'),('내일 오후 3시에 회의 있어?','query'),
                ('내일 오후 3시에 회의 등록해 줄 수 있어?','preview')]:
        assert v16(t)==y,(t,v16(t))


if __name__=='__main__':
    main()
