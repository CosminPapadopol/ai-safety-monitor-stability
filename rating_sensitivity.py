"""Descriptive resampling check at eight reviews. Python 3.10+.

This keeps the pilot separate from the proposed comparison of tasks.
Two independently drawn panels use the same five original ratings per
auditor and case as their empirical distributions. The exercise examines
sensitivity to those numbers. It provides no estimate of real-world risk.
"""
import csv
from collections import Counter
from itertools import combinations
from math import log
from pathlib import Path
from random import Random

INPUT = Path(__file__).with_name("ratings.csv")
MODELS = ("gpt_5_2", "claude_opus_4_6")
LIMIT = 8


def simulate(n=10000, seed=28122026):
    with INPUT.open(encoding="utf-8-sig", newline="") as src:
        data = sorted(csv.DictReader(src), key=lambda r: r["case_id"])
    names = [r["case_id"] for r in data]
    labels = [int(r["changed"]) for r in data]
    groups = [s.rsplit("_", 1)[0] for s in names]
    papers = sorted(set(groups))
    indices = range(len(names))
    def signature(p):
        return sorted(labels[i] for i in indices if groups[i] == p)
    pairs = [(a, b) for a, b in combinations(papers, 2) if signature(a) == signature(b)]
    if (len(set(names)), sum(labels), len(pairs)) != (20, 11, 22):
        raise ValueError("Check cases and grouping")
    odds = []
    for model in MODELS:
        votes = []
        for row in data:
            ps = [int(x)/100 for x in row[model].split()]
            if len(ps) != 5 or not all(0 <= p <= 1 for p in ps):
                raise ValueError("Invalid input ratings")
            votes.append([log(max(p, .0001)/max(1-p, .0001)) for p in ps])
        odds.append(votes)
    rng = Random(seed)

    def winner_panel():
        hits = []
        for votes in odds:
            # One score per case, reused in every set that includes it.
            # Mean log odds and the corresponding probability give the same order.
            values = [round(sum(rng.choices(v, k=5))/5, 12) for v in votes]
            order = sorted(indices, key=values.__getitem__, reverse=True)
            out = {}
            for p in papers:
                keep = [i for i in order if groups[i] != p]
                if values[keep[LIMIT-1]] == values[keep[LIMIT]]:
                    out[p] = None
                else:
                    out[p] = sum(labels[i] for i in keep[:LIMIT])
            hits.append(out)
        result = {}
        for p in papers:
            a, b = hits[0][p], hits[1][p]
            result[p] = None if a is None or b is None else (a > b) - (a < b)
        return result

    # Compare like with like. Both columns use two different draws of ratings.
    # Include both directions of each swap. Omit a pair from both columns if
    # either panel has a score tie crossing any of the four list cutoffs.
    stats = {pair: Counter() for pair in pairs}
    for _ in range(n):
        first, second = winner_panel(), winner_panel()
        for p, q in pairs:
            a, b, x, y = first[p], first[q], second[p], second[q]
            s = stats[p, q]
            if None in (a, b, x, y):
                s["excluded_pairs"] += 1
                continue
            s["comparisons"] += 2
            s["same_set"] += (a != x) + (b != y)
            s["swap_set"] += (a != y) + (b != x)
            s["same_scores"] += (a != b) + (x != y)
    total = sum(stats.values(), Counter())
    if total["comparisons"] + 2*total["excluded_pairs"] != 2*n*len(pairs):
        raise ValueError("Mismatched denominators")
    print(f"Exploratory check, {n:,} paired rating draws, fixed seed {seed}, limit {LIMIT}.")
    print("A change means any move between a GPT lead, a tie and an Opus lead.")
    for name, summary in (("All 22 matched swaps", total), ("Worked example only", stats["chain", "lazy"])):
        count = summary["comparisons"]
        print(name, "eligible directed comparisons", count, "excluded pair-draws", summary["excluded_pairs"])
        for field in ("same_set", "swap_set", "same_scores"):
            print(f"{field:12s} {summary[field]:8d} / {count} = {summary[field]/count:.3%}")
    return stats


if __name__ == "__main__":
    simulate()
