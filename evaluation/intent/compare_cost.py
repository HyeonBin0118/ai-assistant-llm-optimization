"""Run from repo root: python -m evaluation.intent.compare_cost [--live]."""
import argparse
import csv
import getpass
import json
import math
import os
import random
import socket
import statistics
import time
from pathlib import Path

from app.services.hybrid_intent import resolve, rule_intent
from evaluation.intent.evaluate import ROOT, read_cases, v2, v3

# V1 classifier at ef864369c56ca6cfd9381402130cd922a410da87.
PROMPT = """사용자의 입력이 다음 중 어느 것인지 판단해.
- "save": 일정, 지출, 투두를 저장하려는 입력 (예: "내일 3시 치과", "커피 4500원", "운동하기")
- "query": 저장된 데이터에 대해 묻는 질문 (예: "이번 달 지출 어때?", "다음 주 일정 뭐 있어?", "오늘 할 일 알려줘")

반드시 "save" 또는 "query" 중 하나만 응답해. 다른 설명은 붙이지 마."""
MODEL = "gpt-4o-mini"
# Cost guard uses a conservative exchange rate incl. margin, not invoice FX.
USD_LIMIT = 100 / 2000
LOG = Path.home() / ".assistant-intent-v1-v4-360.jsonl"


def usd(prompt, completion, cached=0):
    return ((prompt - cached) * .15 + cached * .075 + completion * .60) / 1e6


def datasets():
    with (ROOT / "holdout.csv").open(encoding="utf-8-sig", newline="") as f:
        new = list(csv.DictReader(f))
    rows = read_cases() + new
    if len(rows) != 360 or len({r["id"] for r in rows}) != 360:
        raise ValueError("Unexpected evaluation rows")
    return rows


def summary(rows, results):
    for group, subset in [("dev", rows[:300]), ("extra", rows[300:]), ("all", rows)]:
        print(group, "model correct/evaluated clarify calls prompt completion USD mean_ms p95_ms")
        for version in ("V1", "V2", "V3", "V4"):
            pairs = [(r, results.get((version, r["id"]))) for r in subset]
            done = [(r, x) for r, x in pairs if x and "prediction" in x]
            if not done:
                continue
            times = sorted(x["ms"] for _, x in done)
            print(version, "%d/%d" % (sum(r["intent"] == x["prediction"] for r,x in done), len(done)),
                  sum(x["prediction"] == "clarify" for _,x in done),
                  sum("prompt" in x for _,x in done),
                  sum(x.get("prompt",0) for _,x in done),
                  sum(x.get("completion",0) for _,x in done),
                  "%.7f" % sum(x.get("usd",0) for _,x in done),
                  "%.5f" % statistics.mean(times), "%.5f" % times[math.ceil(.95*len(times))-1])


def append(record):
    with LOG.open("a", encoding="utf8") as out:
        out.write(json.dumps(record) + "\n")
        out.flush()
        os.fsync(out.fileno())


class Meter:
    """Capture SDK usage for both prompts; journal a reservation before sending."""
    def __init__(self, client, spent):
        self.client, self.spent = client, spent
        self.chat = self.completions = self

    def with_options(self, **options):
        # The shared client already has V4's timeout and no retries.
        return self

    def create(self, **params):
        if params["model"] != MODEL or params["max_tokens"] > 10:
            raise SystemExit("Model or token limit changed")
        size = sum(len(m["content"].encode("utf8")) for m in params["messages"])
        reserve = usd(size + 128, params["max_tokens"])
        if self.spent + reserve > USD_LIMIT or self.count >= 537:
            raise SystemExit("Budget or request cap reached")
        self.count += 1
        append(dict(self.record, usd=reserve, state="pending"))
        start = time.perf_counter()
        try:
            reply = self.client.chat.completions.create(**params)
        except Exception as exc:
            raise SystemExit("Stopped without retry: " + type(exc).__name__) from None
        self.record["ms"] = (time.perf_counter() - start) * 1000 + self.record.get("rule_ms", 0)
        usage = reply.usage
        if usage is None or not reply.choices:
            raise SystemExit("Missing response or usage. Stopping.")
        cached = getattr(getattr(usage, "prompt_tokens_details", None), "cached_tokens", 0) or 0
        cost = usd(usage.prompt_tokens, usage.completion_tokens, cached)
        self.spent += cost
        self.record.update(prompt=usage.prompt_tokens, completion=usage.completion_tokens,
                           cached=cached, usd=cost, model=reply.model)
        if cost > reserve:
            raise SystemExit("Token reservation exceeded")
        return reply


def compare(rows, live=False):
    results, queue, durations = {}, [], {}
    for r in rows:
        for version, fn in [("V2", v2), ("V3", v3), ("V4", rule_intent)]:
            start = time.perf_counter_ns()
            label = fn(r["text"])
            elapsed = (time.perf_counter_ns()-start)/1e6
            if label is None:
                durations[r["id"]] = elapsed
                queue.append((version, r))
            else:
                results[version,r["id"]] = dict(ms=elapsed, prediction=label)
        queue.append(("V1", r))
    print("V1 planned", len(rows), "V4 planned", len(queue)-len(rows))
    if not live:
        print("OFFLINE: V4 excludes deferred cases; clarify counts as incorrect.")
        summary(rows, results)
        return
    if LOG.exists():
        for line in LOG.read_text(encoding="utf8").splitlines():
            x = json.loads(line)
            results[x["version"], x["id"]] = x
    remaining = [(n,r) for n,r in queue if (n,r["id"]) not in results]
    if any(x.get("state") == "pending" for x in results.values()):
        print("Unconfirmed requests excluded, reserved and never retried.")
    if remaining:
        from openai import OpenAI
        try:
            socket.getaddrinfo("api.openai.com", 443)
        except OSError:
            raise SystemExit("DNS unavailable. No new API call.")
        key = os.getenv("OPENAI_API_KEY") or getpass.getpass("OpenAI API key (hidden): ")
        if not key.strip():
            raise SystemExit("No key supplied")
        client = OpenAI(api_key=key.strip(), base_url="https://api.openai.com/v1",
                        max_retries=0, timeout=5)
        meter = Meter(client, sum(x.get("usd",0) for x in results.values()))
        meter.count = len(queue)-len(remaining)
        random.Random(42).shuffle(remaining)
        for i,(version,r) in enumerate(remaining,1):
            meter.record = dict(version=version, id=r["id"])
            if version == "V1":
                reply = meter.create(model=MODEL, max_tokens=10, messages=[
                    {"role":"system", "content":PROMPT}, {"role":"user","content":r["text"]}])
                raw = (reply.choices[0].message.content or "").strip().lower()
                label = "query" if "query" in raw else "save"
            else:
                meter.record["rule_ms"] = durations[r["id"]]
                label = resolve(r["text"], meter)
            meter.record.update(prediction=label, state="done")
            append(meter.record)
            results[version,r["id"]] = meter.record
            if i % 25 == 0:
                print(i, "/", len(remaining), "USD reserved + used", round(meter.spent,6))
    summary(rows, results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="Billable OpenAI requests")
    compare(datasets(), parser.parse_args().live)
