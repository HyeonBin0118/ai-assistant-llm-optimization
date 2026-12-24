"""V10. No outbound access. Freeze thresholds before measuring the new split."""
from collections import Counter
from evaluation.intent.policy_lab import corpus, interaction, norm


def fit():
    from evaluation.intent.local_route import train
    return train(corpus()[:300])


def choose(prob,mode):
    if mode=='binary':
        return 'query' if prob>=.5 else 'preview'
    if prob>=.80:
        return 'query'
    if mode=='both' and prob<=.20:
        return 'preview'
    return 'defer'


def compare():
    data=corpus()
    dev=data[:300]
    # No grid, no development samples. Split was used in past rule experiments.
    later=data[300:360]+data[405:600]+data[705:]
    targets=[r for r in later if interaction(r['text'],'narrow')=='defer']
    assert not set(norm(r['text']) for r in targets) & set(norm(r['text']) for r in dev)
    probs=fit().predict_proba([r['text'] for r in targets])[:,1]
    print('later, deferred',len(later),len(targets),Counter(r['intent'] for r in targets))
    for mode in ('binary','both','query_only'):
        c=Counter((r['intent'],choose(p,mode)) for r,p in zip(targets,probs))
        print(mode,c)
    return targets,probs


def historical():
    from evaluation.intent.replay import load,build
    original,old=load()
    plans=build(original,old)
    for model in ('V1','4.3'):
        c=Counter()
        for r in corpus()[:360]:
            if interaction(r['text'],'narrow')!='defer':
                continue
            event=plans[r['id']][model]
            assert event['usd']>0
            c['count']+=1
            c['usd']+=event['usd']
            c['ms']+=event['ms']
            c['ok' if event['prediction']==r['intent'] else event['prediction']]+=1
        print(model,c)


if __name__=='__main__':
    compare()
    historical()
