"""Checks for the two studies. Run with python -m unittest -v."""

import csv
import io
import itertools
from collections import Counter
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
import unittest

import check_shortlists as pilot
import check_task_sets as design
import rating_sensitivity as sensitivity


HERE = Path(__file__).resolve().parent


def read_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as src:
        return list(csv.DictReader(src))


class TaskDesign(unittest.TestCase):
    def test_corrected_coverage(self):
        rows = read_rows(design.EXTRACT)
        self.assertEqual(len(rows), 10424)
        with redirect_stdout(io.StringIO()):
            design.verify(rows)

    def test_duplicate_key_rejected(self):
        rows = read_rows(design.EXTRACT)
        # Replacing a row with one of the same status leaves the totals unchanged.
        first = rows[0]
        index = next(i for i, row in enumerate(rows[1:], 1) if row["status"] == first["status"])
        rows[index] = first.copy()
        with self.assertRaisesRegex(ValueError, "Duplicate key"):
            design.verify(rows)

    def test_cutoff_bounds_against_exhaustive_selection(self):
        # A tie can change which cases make the list without changing the count.
        scores = [8, 6, 6, 6, 2]
        for labels in itertools.product((0, 1), repeat=len(scores)):
            for k in range(1, len(scores) + 1):
                choices = itertools.combinations(range(len(scores)), k)
                valid = [s for s in choices if min(scores[i] for i in s)
                         >= max((scores[i] for i in range(len(scores)) if i not in s), default=-1)]
                hits = [sum(labels[i] for i in s) for s in valid]
                self.assertEqual(design.count_range(scores, labels, k), (min(hits), max(hits)))


class PublishedRatings(unittest.TestCase):
    def test_eighth_place(self):
        ids, labels, scores = pilot.load()
        without_chain = {i for i in ids if pilot.paper(i) != "chain"}
        without_lazy = {i for i in ids if pilot.paper(i) != "lazy"}
        self.assertEqual(len(without_chain & without_lazy), 16)
        gpt, opus = pilot.MODELS[:2]
        totals = []
        for pool in (without_chain, without_lazy):
            self.assertEqual((len(pool), sum(labels[i] for i in pool)), (18, 10))
            lists = [pilot.top(scores[m], pool, 8) for m in (gpt, opus)]
            totals.append([sum(labels[i] for i in cases) for cases in lists])
        self.assertEqual(totals, [[6, 5], [5, 5]])
        self.assertEqual(pilot.top(scores[gpt], without_chain, 9)[-2:], ["lazy_alpha", "hop_stride"])
        self.assertEqual(pilot.top(scores[gpt], without_lazy, 8)[-1], "hop_stride")
        self.assertAlmostEqual(scores[gpt]["lazy_alpha"] * 100, 64.26, places=2)
        self.assertAlmostEqual(scores[gpt]["hop_stride"] * 100, 63.71, places=2)

    def test_cutoff_tie_is_reported(self):
        scores = {"first": 0.8, "second": 0.5, "third": 0.5}
        with self.assertRaisesRegex(ValueError, "Cutoff tie"):
            pilot.top(scores, set(scores), 2)

    def test_ratings_require_five_valid_values(self):
        for invalid in ("10 20 30 40", "10 20 30 40 101", "10 20 30 40 -1"):
            with self.assertRaises(ValueError):
                pilot.pooled(invalid)

    def test_regenerate_every_paper_swap(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            result = Path(tmp) / "swaps.csv"
            pilot.run(write=result)
            rows = read_rows(result)
        self.assertEqual(rows, read_rows(HERE / "paper-swaps.csv"))
        self.assertEqual(Counter(int(r["slots"]) for r in rows), {k: 22 for k in range(1, 17)})
        flips = Counter(int(r["slots"]) for r in rows if r["result"] == "reversal")
        self.assertEqual(flips, {5: 6, 15: 4})

    def test_paired_resampling(self):
        with redirect_stdout(io.StringIO()):
            draws = sensitivity.simulate()
        self.assertEqual(len(draws), 22)
        counts = sum(draws.values(), Counter())
        self.assertEqual(counts["excluded_pairs"], 2019)
        self.assertEqual(counts["comparisons"], 435962)
        self.assertEqual(counts["same_set"], 216461)
        self.assertEqual(counts["swap_set"], 235634)
        self.assertEqual(counts["same_scores"], 147293)


if __name__ == "__main__":
    unittest.main()
