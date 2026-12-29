"""Offline V4.4 experiment. Run python -m evaluation.intent.cascade.

Reuses prior responses by row ID. Summed API waits omit local overhead.
V1 coerces non-query responses to save, so evaluate a query-only variant.
No API calls or database writes.
"""
from evaluation.intent.replay import build, load, rule_intent, score


def cascade(row, routes, primary, fallback, query_only=False):
    first = routes[primary]
    if rule_intent(row["text"]) is not None or first["prediction"] != "clarify":
        return first
    second = routes[fallback]
    label = second["prediction"]
    if query_only and label != "query":
        label = "clarify"
    return dict(prediction=label, calls=2, usd=first["usd"] + second["usd"],
                ms=first["ms"] + second["ms"])


def main():
    rows, old = load()
    plans = build(rows, old)
    versions = ["V1", "V4", "4.1", "4.2", "4.3", "gate"]
    for row in rows:
        routes = plans[row["id"]]
        if any(v not in routes for v in versions):
            raise ValueError("Complete all three prompt trials before replay")
        routes["economy"] = cascade(row, routes, "4.1", "4.3")
        routes["query_only"] = cascade(row, routes, "4.3", "V1", True)
        routes["both"] = cascade(row, routes, "4.3", "V1")
    for group in (rows[:300], rows[300:], rows):
        for name in versions + ["economy", "query_only", "both"]:
            print(name, score(group, plans, name))


if __name__ == "__main__":
    main()
