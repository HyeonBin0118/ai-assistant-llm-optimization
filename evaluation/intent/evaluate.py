"""Run with Python 3.10+ from any directory. No network, API key or DB."""
import csv
import platform
import random
import re
import statistics
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# Frozen routing code. Only the function names differ from the two commits.
# v2 from f451cedf3f5abd595adbbf59a8fa69ffd29aabe4 · app/services/rag_service.py
# 키워드 기반 의도 분류 (LLM 호출 없이 1ms 안에 판단)
QUERY_KEYWORDS = [
    "어때", "얼마", "알려줘", "뭐야", "있어", "정리해줘",
    "요약해줘", "보여줘", "알고싶어", "궁금해", "뭐 했어",
    "얼마나", "몇 번", "몇 개", "어디서", "언제", "어떻게",
    "총", "합계", "평균", "많이", "적게", "자주"
]


def v2(text_input: str) -> str:
    """LLM 호출 없이 키워드 기반으로 의도 분류. O(n) 키워드 매칭으로 1ms 안에 판단."""
    if any(kw in text_input for kw in QUERY_KEYWORDS):
        return "query"
    return "save"


# v3 from c89646f09554db7509a18a5d37377e5f4f3f2ca7 · app/services/rag_service.py
# 시간 표현이 있는 일정 진술과 조회 질문을 구분한다.
_CLOCK = re.compile(r"\d{1,2}시(?!간)(?:\d{1,2}분|반)?")
_REMINDER = re.compile(r"(?:\d+|한|두|세)(?:분|시간)전에(?:알려줘|알림|알려주세요)$")
_QUERY = re.compile(
    r"어때|얼마|알려줘|알려주세요|뭐야|뭐가?있|정리해줘|요약해줘|보여줘|"
    r"알고싶어|궁금해|뭐했어|몇(?:번|개|시|건|원)|어디서|언제|어떻게|"
    r"합계|평균|총|많이|적게|자주|무슨|어떤|있나요|있니|있을까"
)


def v3(text_input: str) -> str:
    """명시적인 조회 표현을 우선하고, 시각이 없는 '있어'는 조회로 본다."""
    text = re.sub(r"\s+", "", text_input).rstrip(".!。！")
    if text.endswith(("?", "？")):
        return "query"
    # 수량이 명시된 지출이나 반복 습관을 기록하는 문장도 있다.
    if re.search(r"총\d+(?:만|천)?원(?:썼어|결제|지출)$", text) or re.search(
        r"(?:많이|적게|자주).+기$", text
    ):
        return "save"
    has_time = bool(_CLOCK.search(text))
    if has_time and _REMINDER.search(text):
        return "save"
    if _QUERY.search(text):
        return "query"
    if "있어" in text:
        if has_time and text.endswith(("있어", "있어요")):
            return "save"
        return "query"
    return "save"


MODELS = {"V2": v2, "V3": v3}


def read_cases():
    with (ROOT / "cases.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    expected = {(i, c): n for i, n in [("save", 60), ("query", 40)]
                for c in ("schedule", "expense", "todo")}
    counts = Counter((r["intent"], r["category"]) for r in rows)
    if counts != expected or len({r["id"] for r in rows}) != 300:
        raise ValueError("Invalid labels, IDs or counts")
    texts = {"".join(r["text"].split()) for r in rows}
    if "" in texts or len(texts) != 300 or Counter(r["ambiguous"] for r in rows) != {"1":18,"0":282}:
        raise ValueError("Check text and ambiguity flags")
    return rows


def metrics(rows, name):
    counts = Counter((r["intent"], r[name]) for r in rows)
    tp, tn = counts["query", "query"], counts["save", "save"]
    fp, fn = counts["save", "query"], counts["query", "save"]
    def ratio(a, b):
        return round(100 * a / b, 2) if b else None
    return [tp, tn, fp, fn, ratio(tp+tn, len(rows)), ratio(tp, tp+fp),
            ratio(tp, tp+fn), ratio(2*tp, 2*tp+fp+fn)]


def timing(rows):
    # Warm up, shuffle identically, alternate first model. Excludes file IO.
    rng = random.Random(42)
    texts = [r["text"] for r in rows]
    samples = {name: [] for name in MODELS}
    for i in range(34):
        rng.shuffle(texts)
        for name in list(MODELS)[::1 if i % 2 == 0 else -1]:
            predict = MODELS[name]
            start = time.perf_counter_ns()
            for _ in range(10):
                for item in texts:
                    predict(item)
            elapsed = time.perf_counter_ns() - start
            if i >= 4:
                samples[name].append(elapsed / (10 * len(rows) * 1000))
    return {name: round(statistics.median(values), 3) for name, values in samples.items()}


def main():
    rows = read_cases()
    for row in rows:
        for name, predict in MODELS.items():
            row[name] = predict(row["text"])
            if row[name] not in ("save", "query"):
                raise ValueError(row["id"])
    print("scope model TP TN FP FN accuracy precision recall F1 (%)")
    for scope, sample in [("all", rows), ("clear", [r for r in rows if r["ambiguous"] == "0"])]:
        for name in MODELS:
            print(scope, name, *metrics(sample, name))
    for key in dict.fromkeys((r["intent"], r["category"]) for r in rows):
        part = [r for r in rows if (r["intent"], r["category"]) == key]
        print(*key, len(part), *(sum(r[n] == r["intent"] for r in part) for n in MODELS))
    print("correct (V2,V3)", Counter((r["V2"]==r["intent"], r["V3"]==r["intent"]) for r in rows))
    print(platform.system(), platform.python_version(), "median us/text", timing(rows))
    with (ROOT / "errors.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(r for r in rows if any(r[n] != r["intent"] for n in MODELS))


if __name__ == "__main__":
    main()
