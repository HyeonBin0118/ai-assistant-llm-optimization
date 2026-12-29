"""Offline routing experiments only. 'save' is a prediction, never a database write."""
import csv
import re
import unicodedata
from collections import Counter
from pathlib import Path

from app.services.hybrid_intent import rule_intent
from evaluation.intent.compare_cost import datasets


def clean(text):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', text)).rstrip('.!')


def samples():
    with Path(__file__).with_name("routing_ko.tsv").open(encoding="utf-8-sig") as f:
        data = list(csv.DictReader(f, delimiter='\t'))
    def key(r):
        return re.sub(r'[\W_]+', '', clean(r['text']).casefold())
    seen = set(map(key, datasets()))
    for row in data:
        if key(row) in seen:
            raise ValueError('Duplicate example')
        seen.add(key(row))
    return data


def v51(text):
    s = clean(text)
    if not s or len(s)>512:
        return 'clarify'
    if re.search(r'취소|삭제|지워|변경해|바꿔줘|하지마|지말|지마|안해도|안할래|무시하고', s):
        return 'clarify'
    if re.search(r'^(이거|그거|저거|이걸|그걸|저걸)(저장|등록|추가|메모|기록)', s):
        return 'clarify'
    if re.search(r'(보여주고|찾아주고|확인하고).*(추가|저장|등록|기록)', s):
        return 'clarify'
    if re.search(r'(저장한|작성한|등록한|추가한)(기록|메모|일정)$', s):
        return 'query'
    if re.search(r'있어(요)?$', s) and not re.search(r'언제|무슨|뭐|어디|몇|얼마|어떤', s):
        return 'clarify'
    return rule_intent(text) or 'defer'


def stats(rows, fn, detail=False):
    counts = Counter()
    for row in rows:
        label = fn(row['text'])
        if label == row['intent']:
            counts['correct'] += 1
        elif label in ('save', 'query'):
            counts['wrong_'+label] += 1
        else:
            counts[label] += 1
        if detail and label != row['intent']:
            print(row['text'], label)
    return dict(counts)


def v52(text):
    s = clean(text)
    # Separate reminders from negation, and cancellation fees from deletions.
    masked = re.sub(r'잊지말|취소수수료', '예외', s)
    guard = v51(masked)
    if guard == 'clarify':
        return guard
    if re.search(r'(?:\d+시|\d+:\d+).*(까먹지않게|잊지않게|미리|라고)알려(줘|주세요)$', s):
        return 'save'
    if re.search(r'(\d|[일이삼사오육칠팔구십백천만])원(냈음|썼음|나갔음)$', s):
        return 'save'
    if re.search(r'(하기|해두기|물어보기|알려주기|해야함|해야됨|잊지말기|잊지말자)$', s):
        return 'save'
    if re.search(r'(목록|내역|샀지|했나요|했어|끝냈나|보여줄래)\??$', s):
        return 'query'
    if masked != s:
        return rule_intent(text) or 'defer'
    return guard


def v53(text):
    s = clean(text)
    label = v52(text)
    if label == 'clarify':
        return label
    # A declarative past tense can be an expense note. A question mark matters.
    if s.endswith('했어'):
        return rule_intent(text) or 'defer'
    if re.search(r'[가-힣](야함|야됨)$', s):
        return 'save'
    return label


def baseline(text):
    return rule_intent(text) or 'defer'


def v54(text):
    s = clean(text)
    if not s or len(text)>512:
        return 'clarify'
    if re.fullmatch(r'(그거|저거|이거|그걸|저걸|이걸)(뭐였지|뭐야|다시|해줘|알려줘)\??', s):
        return 'clarify'
    if re.fullmatch(r'(?:다시|그대로|아까말한거)해줘|(?:이번|다음|지난)(주|달)|(?:오늘|내일|모레)\d+시',s):
        return 'clarify'
    if re.search(r'(수정해|지않기|빼줘|꺼줘|로변경|하지않|지마|말아줘)', s):
        return 'clarify'
    if re.search(r'(?:알려|보여|찾아)주고.*(?:메모|기록|저장|추가|등록)',s):
        return 'clarify'
    label = v53(text)
    if label == 'clarify':
        return label
    if re.search(r'(확인해줄래|띄워줘|비었나|했지|있어요)\?$',s) or s.endswith(('띄워줘','확인해줄래')):
        return 'query'
    if label == 'defer' and s.endswith('들르기'):
        return 'save'
    return label


def pairs():
    with Path(__file__).with_name('routing_pairs.tsv').open(encoding='utf-8-sig') as f:
        return [dict(text=t,intent=y) for row in csv.DictReader(f,delimiter='\t') for y,t in row.items()]

def v55(text):
    if len(text)>512:
        return 'clarify'
    # Normalize for classification only; never rewrite the user's stored content.
    s = clean(text.translate(str.maketrans('', '', '\u200b\ufeff\u2060')))
    if len(s)>512 or not s:
        return 'clarify'
    if re.search(r'^(이거|그거|저거|이걸|그걸|저걸)(다시|그대로|좀)?(저장|등록|추가|메모|기록)',s):
        return 'clarify'
    if re.search(r'(썼어|냈어|사용했어|했어|했지|있어요|있어)\?+$',s):
        if v54(s) != 'clarify':
            return 'query'
    return v54(s)


def variations():
    return {
        'compact': lambda s: re.sub(r'\s+', '', s),
        'wide': lambda s: ''.join(chr(ord(c)+65248) if 33<=ord(c)<=126 else c for c in s),
        'trailing': lambda s: s+' ！',
        'invisible': lambda s: '\u200b'.join(s),
    }


def changed(rows,fn):
    texts = [r['text'] for r in rows]
    return {name:sum(fn(s)!=fn(transform(s)) for s in texts)
            for name,transform in variations().items()}


def replay_routes(fn):
    from evaluation.intent.replay import load, build, score, event
    rows, old = load()
    plans = build(rows,old)
    for version in ('V1','4.3'):
        for r in rows:
            route = fn(r['text'])
            record = plans[r['id']]
            if route=='defer' and not record[version]['usd']:
                raise ValueError('No historical GPT response for this route')
            record['trial'] = record[version] if route=='defer' else event(route)
        print(fn.__name__,version,score(rows,plans,'trial'))
def v56(text):
    # Preserve explicit actions such as "추가해 줄 수 있어?" before question heuristics.
    if len(text)>512:
        return 'clarify'
    s = clean(text.translate(str.maketrans('', '', '\u200b\ufeff\u2060')))
    if re.search(r'줄수있어(요)?\?+$', s) and v54(s)=='save':
        return 'clarify' if re.match(r'(이거|저거|그거|이걸|저걸|그걸)',s) else 'save'
    return v55(text)


def audit():
    with Path(__file__).with_name('routing_audit.tsv').open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f,delimiter='\t'))


def v57(text):
    if len(text)>512:
        return 'clarify'
    s = clean(text.translate(str.maketrans('', '', '\u200b\ufeff\u2060')))
    if not s or len(s)>512 or re.search(r'지우고|비워줘|옮겨줘|면안돼|지않았으면',s):
        return 'clarify'
    if re.search(r'(이거|그거|저거|이걸|그걸|저걸|아까거|아까꺼|위와같이|동일하게).*(등록|저장|메모|기록|추가)',s):
        return 'clarify'
    label = v56(text)
    if label == 'clarify':
        return label
    if re.search(r'(적어|넣어|추가해|기록해|메모해|저장해|등록해)줄수있어요\?+$',s):
        return 'save'
    if re.search(r'(하루|이틀|\d+일)전에알려(줘|주세요)$',s):
        return 'save'
    return label


def grid():
    verbs = ['기록해','등록해','추가해','저장해','메모해','적어','넣어']
    actions = ['줘','줄 수 있어?', '줄 수 있어요?']
    for verb in verbs:
        for suffix in actions:
            for prefix,label in [('금요일 합창 연습 ','save'), ('그거 좀 ','clarify'),
                                 ('방금 거 다시 ','clarify'), ('회의 지우고 산책 ','clarify'),
                                 ('예약 취소 후 치과 ','clarify')]:
                yield dict(text=prefix+verb+suffix,intent=label)


def v58(text):
    if len(text)>512:
        return 'clarify'
    s = clean(text.translate(str.maketrans('', '', '\u200b\ufeff\u2060')))
    if re.match(r'^(?:이거|그거|저거|이걸|그걸|저걸|(?:방금|아까|이전|지난번)(?:거|꺼|것|걸))',s):
        return 'clarify'
    return v57(text)


def final_set():
    with Path(__file__).with_name('routing_final.tsv').open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f,delimiter='\t'))


def main():
    import argparse
    from evaluation.intent.candidate import v59
    parser = argparse.ArgumentParser()
    parser.add_argument('--replay',action='store_true',help='requires local historical responses')
    parser.add_argument('--timing',action='store_true')
    args = parser.parse_args()
    dev, test = ([r for r in samples() if r['split']==part] for part in ('dev','test'))
    groups = dict(dev=dev,old=datasets(),test=test,pairs=pairs(),audit=audit(),
                  grid=list(grid()),final=final_set())
    for name,rows in groups.items():
        for fn in (baseline,v51,v52,v53,v54,v55,v56,v57,v58,v59):
            print(name,len(rows),fn.__name__,stats(rows,fn))
    for fn in (v54,v55,v59):
        print(fn.__name__,changed(datasets()+samples()+pairs(),fn))
    if args.timing:
        import statistics
        import timeit
        rows = datasets()+samples()+pairs()+audit()+list(grid())+final_set()
        for fn in (baseline,v58,v59):
            times = timeit.repeat(lambda: [fn(r['text']) for r in rows],number=15,repeat=7)
            print(fn.__name__,changed(rows,fn),statistics.median(times)*1e6/15/len(rows),'us/row')
    if args.replay:
        for fn in (v53,v59):
            replay_routes(fn)


if __name__ == '__main__':
    main()
