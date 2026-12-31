"""Offline routing coverage only. Run python -m evaluation.intent.hybrid_eval."""
import csv
from collections import Counter

from app.services.hybrid_intent import rule_intent
from evaluation.intent.evaluate import ROOT, read_cases, v2, v3


def score(rows):
    totals = Counter()
    for row in rows:
        text, gold = row["text"], row["intent"]
        for model in [v2, v3]:
            totals[model.__name__] += int(model(text) == gold)
        route = rule_intent(text)
        if route is None:
            totals["defer"] += 1
        elif route == "clarify":
            totals["clarify"] += 1
        elif route == gold:
            totals["correct"] += 1
        else:
            totals["wrong_" + route] += 1
            print("error", row["id"], route, text)
    direct = len(rows) - totals["defer"] - totals["clarify"]
    print(len(rows), dict(totals), "direct", direct)
    if direct:
        print("conditional accuracy %.2f%%" % (100 * totals["correct"] / direct))
    print("rules cover %.2f%%" % (100 * direct / len(rows)))


if __name__ == "__main__":
    dev = read_cases()
    with (ROOT / "holdout.csv").open(encoding="utf-8-sig", newline="") as f:
        new = list(csv.DictReader(f))
    if len(new) != 60 or len({"".join(r["text"].split()) for r in dev + new}) != 360:
        raise ValueError("Unexpected size or duplicate text")
    if Counter(r["intent"] for r in new) != {"save": 36, "query": 24}:
        raise ValueError("Unexpected labels")
    score(dev)
    score(new)
