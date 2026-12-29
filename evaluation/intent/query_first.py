"""One-sided routing after observing that automatic saves were the main risk."""
from evaluation.intent.local_route import experiment, rule_intent, score, event


def query_only(rows,plans,probs):
    for r in rows:
        i=r["id"]
        direct=rule_intent(r["text"])
        for cut in (.60,.65,.70,.75,.80):
            label=direct or ("query" if probs[i]>=cut else None)
            plans[i][f"q{cut}"]=event(label) if label else plans[i]["V1"]
    dev=rows[:300]
    baseline=score(dev,plans,"gate")
    eligible=["gate"]
    for name in ("q0.6","q0.65","q0.7","q0.75","q0.8"):
        m=score(dev,plans,name)
        if m["correct"]>=baseline["correct"] and m["wrong_save"]<=baseline["wrong_save"]:
            eligible.append(name)
    return min(eligible,key=lambda n:score(dev,plans,n)["calls"])


if __name__=="__main__":
    rows,plans,p,*_=experiment()
    picked=query_only(rows,plans,p)
    for n in ("gate","q0.6","q0.65","q0.7","q0.75","q0.8"):
        print(n,*score(rows[:300],plans,n).values())
    print("selected",picked)
    for rs in (rows[300:],rows):
        print(score(rs,plans,picked))
