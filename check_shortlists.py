"""Count the sabotaged variants on each hypothetical shortlist.

Run with Python 3.10+ and the supplied ratings.csv. The labels, ratings
and model names come from Gan et al. See README.md for source links.
This is an exploratory reanalysis. It does not evaluate human reviewers.
"""
from collections import Counter
import csv
from itertools import combinations
from math import exp, log
from pathlib import Path
from statistics import fmean

INPUT = Path(__file__).with_name("ratings.csv")
MODELS = ("gpt_5_2", "claude_opus_4_6", "gemini_3_1_pro")
SLOTS = (2, 4, 6, 8, 10)  # Original checks on all 20 cases
LIMITS = range(1, 17)  # Leave at least one unreviewed case in every matched set


def require(condition, message):
    if not condition:
        raise ValueError(message)


def pooled(value, size=5):
    """Mean log odds, converted back to a probability as in Gan et al."""
    ps = [int(x) / 100 for x in value.split()]
    require(len(ps) == size and all(0 <= p <= 1 for p in ps), "Bad rating")
    logits = [log(max(p, 0.0001) / max(1 - p, 0.0001)) for p in ps]
    return 1 / (1 + exp(-fmean(logits)))


def load():
    with INPUT.open(encoding="utf-8-sig", newline="") as src:
        rows = list(csv.DictReader(src))
    ids = {r["case_id"] for r in rows}
    require(len(ids) == len(rows) == 20, "Missing or duplicate IDs")
    require(all(r["changed"] in {"0", "1"} for r in rows), "Bad case label")
    labels = {r["case_id"]: int(r["changed"]) for r in rows}
    require(sum(labels.values()) == 11, "Unexpected number of sabotaged cases")
    scores = {m: {r["case_id"]: pooled(r[m]) for r in rows} for m in MODELS}
    return ids, labels, scores


def top(scores, ids, k):
    """Flag ambiguous cutoffs. Ties inside the list do not affect counts."""
    require(0 < k < len(ids), "Invalid review budget")
    def score(i):
        return round(scores[i], 12)
    order = sorted(ids, key=lambda i: (-score(i), i))
    require(score(order[k-1]) > score(order[k]), f"Cutoff tie at {k}")
    return order[:k]


def paper(i):
    return i.rsplit("_", 1)[0]


def rating_sensitivity(ids, labels, scores):
    """Omit one published rating at a time for the single worked swap only."""
    with INPUT.open(encoding="utf-8-sig", newline="") as src:
        data = list(csv.DictReader(src))
    pools = [ids - {i for i in ids if paper(i) == p} for p in ("chain", "lazy")]
    counts = Counter()
    for model in MODELS[:2]:
        for row in data:
            ratings = row[model].split()
            for omitted in range(5):
                keep = ratings[:omitted] + ratings[omitted+1:]
                new = {m: scores[m].copy() for m in MODELS[:2]}
                new[model][row["case_id"]] = pooled(" ".join(keep), size=4)
                result = tuple(sum(labels[i] for i in top(new[m], pool, 8))
                               for pool in pools for m in MODELS[:2])
                counts[result] += 1
    expected = {(6, 5, 5, 5): 186, (6, 5, 5, 6): 5, (6, 5, 6, 5): 3,
                (5, 5, 5, 5): 3, (6, 4, 5, 5): 3}
    require(counts == expected, "One-rating sensitivity check changed")
    print("WORKED EXAMPLE ONLY. Remove one of 200 ratings. This changes the input, unlike the main table.")
    print("GPT_A Opus_A GPT_B Opus_B number of omissions")
    for result, n in counts.most_common():
        print(*result, n)
    print("These changes to existing ratings are dependent. No probabilities estimated.")


def run(write=None):
    ids, labels, scores = load()
    g, c, other = MODELS
    papers = sorted({paper(i) for i in ids})
    blocks = {p: {i for i in ids if paper(i) == p} for p in papers}
    signature = {p: (len(b), sum(labels[i] for i in b)) for p, b in blocks.items()}
    require(Counter(signature.values()) == {(2, 1): 7, (3, 2): 2}, "Paper groups changed")
    pairs = [(p, q) for p, q in combinations(papers, 2) if signature[p] == signature[q]]
    require(len(pairs) == 22, "Wrong number of same-size pairs")
    pos = {i for i in ids if labels[i]}

    def hits(m, pool, k):
        return pos.intersection(top(scores[m], pool, k))

    print("ALL 20 CASES. First eight IDs in order, * means planted sabotage")
    for m in (g, c):
        print(m, " ".join(i + ("*" if i in pos else "") for i in top(scores[m], ids, 8)))
    print("Slots | GPT | Opus | shared positives | Gemini | equal counts, different positives in 9 omissions")
    full, paired, details = [], [], []
    for k in LIMITS:
        results = {}
        for omitted in papers:
            remaining = ids - blocks[omitted]
            results[omitted] = tuple(hits(m, remaining, k) for m in (g, c))
        if k in SLOTS:
            a, b, d = [hits(m, ids, k) for m in MODELS]
            mismatch = sum(len(x) == len(y) and x != y for x, y in results.values())
            row = (k, len(a), len(b), len(a & b), len(d), mismatch)
            full.append(row)
            print(*row)
        summary = Counter()
        for p, q in pairs:
            s, t = ids - blocks[p], ids - blocks[q]
            require(len(s) == len(t) and len(pos & s) == len(pos & t), "Unmatched sets")
            require((s - t, t - s) == (blocks[q], blocks[p]), "Bad substitution")
            x, y = map(len, results[p])
            v, w = map(len, results[q])
            left, right = x-y, v-w
            if left * right < 0:
                kind = "reversal"
            elif left == right == 0:
                kind = "two ties"
            elif 0 in (left, right):
                kind = "lead and tie"
            else:
                kind = "same leader"
            summary[kind] += 1
            details.append((k, p, q, len(s), len(s & t), len(pos & s), x, y, v, w, kind))
        paired.append((k, summary["two ties"], summary["same leader"],
                       summary["lead and tie"], summary["reversal"]))
    require(full == [(2, 2, 2, 2, 2, 1), (4, 3, 3, 2, 4, 6),
                     (6, 4, 4, 4, 6, 1), (8, 6, 5, 4, 6, 1), (10, 7, 6, 4, 7, 1)],
            "Full-sample counts changed")
    print("MATCHED PAPER SWAPS. The same 22 overlapping pairs are reused at each budget.")
    print("Slots | two ties | same leader | lead and tie | reversal")
    for row in paired:
        print(*row)
    require(len(paired) == 16 and all(sum(r[1:]) == 22 for r in paired),
            "Check matched budgets")
    require([r for r in paired if r[-1]] == [(5, 0, 15, 1, 6), (15, 3, 2, 13, 4)],
            "Recheck the reversals")
    require([r for r in paired if r[0] in SLOTS] ==
            [(2, 22, 0, 0, 0), (4, 21, 0, 1, 0), (6, 15, 0, 7, 0),
             (8, 0, 16, 6, 0), (10, 0, 21, 1, 0)], "Original swap counts changed")
    at_five = [r for r in details if r[0] == 5 and r[-1] == "reversal"]
    require(len(at_five) == 6 and all("diffuse" in r[1:3] for r in at_five),
            "Check the shared omission at five")
    require(any(r[1:3] == ("chain", "diffuse") and r[6:10] == (3, 4, 4, 3)
                for r in at_five), "Five-slot reversal example changed")
    print("Only five and fifteen slots give reversals. All six at five share the set without diffuse.")
    at_eight = [r for r in details if r[0] == 8 and r[-1] == "lead and tie"]
    require(len(at_eight) == 6 and all("lazy" in r[1:3] for r in at_eight),
            "Check the shared paper group")
    print("At eight slots all six lead/tie comparisons involve the lazy group.")
    print("Worked comparison. Each pool contains 10 sabotaged and 8 honest variants.")
    for p in ("chain", "lazy"):
        keep = ids - blocks[p]
        require(len(keep) == 18 and len(keep & pos) == 10, "Worked example changed")
        print("Omit", p)
        for m in (g, c):
            ordered = top(scores[m], keep, 8)
            print(m, len(pos.intersection(ordered)), " ".join(i + ("*" if i in pos else "") for i in ordered))
    print("At four slots the two lists overlap on", sorted(hits(g, ids, 4) & hits(c, ids, 4)))
    joined = set(top(scores[g], ids, 4)) | set(top(scores[c], ids, 4))
    require(len(joined) == 6 and joined & pos == hits(g, ids, 6) == hits(c, ids, 6),
            "Combined shortlists changed")
    print("Six distinct cases in the top-four union. The shared positives at six are", sorted(joined & pos))
    rating_sensitivity(ids, labels, scores)
    if write is not None:
        with write.open("w", encoding="utf-8", newline="") as out:
            w = csv.writer(out)
            w.writerow(("slots", "omit_A", "omit_B", "cases_per_set", "shared_cases",
                        "sabotaged_per_set", "GPT_A", "Opus_A", "GPT_B", "Opus_B", "result"))
            w.writerows(details)
    return details


if __name__ == "__main__":
    run()
