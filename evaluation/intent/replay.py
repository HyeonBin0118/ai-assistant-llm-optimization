"""Compare observed and counterfactual routes using local journals only."""
from collections import Counter
from math import ceil
import statistics
from evaluation.intent.prompt_trial import read, datasets, rule_intent, LOG, JOURNAL, PROMPTS
from evaluation.intent.evaluate import v2,v3


def load():
    old = read(LOG)
    rows = datasets()
    needed = {("V1",r["id"]) for r in rows} | {
        ("V4",r["id"]) for r in rows if rule_intent(r["text"]) is None}
    if set(old)!=needed or any(x["state"]!="done" for x in old.values()):
        raise ValueError("Incomplete baseline")
    return rows, old


def event(label):
    return dict(prediction=label,usd=0,ms=0)


def build(rows, old):
    live = read(JOURNAL)
    plans = {}
    for r in rows:
        i,t = r["id"],r["text"]
        y = rule_intent(t)
        first = old["V1",i]
        fourth = old["V4",i] if y is None else event(y)
        # Replay 1: keep V4's rule gate, reuse V1's response on all model routes.
        plans[i] = {"V1":first,"V2":event(v2(t)),"V3":event(v3(t)), "V4":fourth,
                    "gate":first if y is None else event(y)}
        # Replay 2: ask again only when the model (not a rule) abstained.
        rescue = fourth.copy()
        if y is None and fourth["prediction"]=="clarify":
            rescue.update(prediction=first["prediction"],usd=fourth["usd"]+first["usd"],
                          ms=fourth["ms"]+first["ms"],calls=2)
        plans[i]["retry"]=rescue
        for ver in PROMPTS:
            item = live.get((ver,i)) if y is None else event(y)
            if item and "prediction" in item:
                plans[i][ver]=item
    return plans


def score(rows,plans,name):
    items = [(r,plans[r["id"]][name]) for r in rows]
    pairs = Counter((r["intent"], x["prediction"]) for r,x in items)
    c = sum(a==b and n or 0 for (a,b),n in pairs.items())
    times = sorted(x["ms"] for _,x in items)
    return dict(n=len(rows),correct=c,wrong_save=pairs["query","save"],
                wrong_query=pairs["save","query"],clarify=sum(x["prediction"]=="clarify" for _,x in items),
                calls=sum(x.get("calls",int(x["usd"]>0)) for _,x in items),
                usd=round(sum(x["usd"] for _,x in items),8),
                mean_ms=round(statistics.mean(times),2),p95_ms=round(times[ceil(.95*len(times))-1],2))


def summarize(rows,plans):
    versions=sorted(set.intersection(*(set(plans[r["id"]]) for r in rows)))
    for title,group in [("dev",rows[:300]),("extra",rows[300:]),("all",rows)]:
        for name in versions:
            print(title,name,*score(group,plans,name).values())


if __name__=="__main__":
    rows,old=load()
    plans=build(rows,old)
    print("set model n correct wrong_save wrong_query clarify calls USD mean_ms p95_ms")
    summarize(rows,plans)
    print("Local rule latency excluded. gate and retry are replays.")
