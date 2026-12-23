"""Train on 300 development texts only. Compare out-of-fold policies and freeze one."""
import re
from collections import Counter
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.model_selection import StratifiedKFold
from evaluation.intent.replay import load,build,score,event,rule_intent


def model():
    return make_pipeline(
        TfidfVectorizer(analyzer="char",ngram_range=(1,4),sublinear_tf=True,
                        preprocessor=prepare),
        LogisticRegression(C=6,class_weight="balanced",random_state=42,max_iter=1000,solver="liblinear"))


def prepare(text):
    text=re.sub(r"\d[\d,]*","#",re.sub(r"\s+","",text.lower())).rstrip(".!")
    return "^"+text+"$"


def train(rows):
    return model().fit([r["text"] for r in rows],[int(r["intent"]=="query") for r in rows])


def estimates(dev,other):
    # Keep each held-out fold separate from vocabulary fitting and model training.
    out={}
    folds=StratifiedKFold(n_splits=5,shuffle=True,random_state=42)
    for a,b in folds.split(dev,[r["category"]+r["intent"] for r in dev]):
        clf=train([dev[i] for i in a])
        out.update(zip([dev[i]["id"] for i in b],clf.predict_proba([dev[i]["text"] for i in b])[:,1]))
    if other:
        out.update(zip([r["id"] for r in other],train(dev).predict_proba([r["text"] for r in other])[:,1]))
    return out


def local_label(p,threshold):
    if p >= threshold:
        return "query"
    if p <= 1-threshold:
        return "save"
    return None


def add(rows,plans,p,thresholds):
    for r in rows:
        i=r["id"]
        plans[i]["local"]=event(local_label(p[i],.50))
        direct=rule_intent(r["text"])
        for threshold in thresholds:
            label=direct or local_label(p[i],threshold)
            plans[i][f"mix{threshold}"]=event(label) if label else plans[i]["V1"]


def select(dev,plans,thresholds):
    # Require no increase in false saves or total errors over the gate on development.
    ref=score(dev,plans,"gate")
    candidates=["gate"]
    for t in thresholds:
        name=f"mix{t}"
        result=score(dev,plans,name)
        if result["wrong_save"]<=ref["wrong_save"] and result["correct"]>=ref["correct"]:
            candidates.append(name)
    return min(candidates,key=lambda name:score(dev,plans,name)["calls"])


def experiment():
    rows,old=load()
    plans=build(rows,old)
    dev,extra=rows[:300],rows[300:]
    p=estimates(dev,extra)
    thresholds=(.60,.70,.80,.90,.95)
    add(rows,plans,p,thresholds)
    chosen=select(dev,plans,thresholds)
    return rows,plans,p,chosen,thresholds


if __name__=="__main__":
    rows,plans,p,chosen,ts=experiment()
    for name in ["local","gate"]+[f"mix{t}" for t in ts]:
        print("dev",name,*score(rows[:300],plans,name).values())
    print("chosen",chosen)
    for name in dict.fromkeys(["local","gate",chosen]):
        for label,rs in [("extra",rows[300:]),("all",rows)]:
            print(label,name,*score(rs,plans,name).values())
    for r in rows:
        if r["intent"]=="query" and plans[r["id"]][chosen]["prediction"]=="save":
            print(r["id"],r["text"],round(p[r["id"]],3))
