"""Pre-analysis feasibility check for matched task substitutions.

Use Python 3.10+ and the published CSV alongside coverage_check.py. This checks
coverage, task grouping, and dimensions. No model is ranked and no outcome
statistic is computed. A run key is a record identifier, not a claim of
statistical independence. Never interpret resamples as new observations.

Input: Ward et al., CTRL-ALT-DECEIT. The file is in neurips_results at
https://github.com/TeunvdWeij/ctrl-alt-deceit/tree/90c7f0e5144ea5d830d2769e4b776d32f9f6da06
"""

import csv
from collections import Counter, defaultdict
from itertools import combinations
from math import isfinite
from pathlib import Path
from random import Random

SOURCE = Path(__file__).with_name("monitor_extracted_scores_2025-10-21_21-47-04.csv")
FIELDS = ("code_included", "cot_included", "plan_included", "task_score_included")
CONDITIONS = {("regular", ""), ("sabotage", "True"), ("sabotage", "False")}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def groups(path):
    valid, meta, settings, seen = defaultdict(set), {}, {}, set()
    task_flags, prompt_lengths = {}, defaultdict(dict)
    csv.field_size_limit(16 * 1024 * 1024)
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for record in csv.DictReader(stream):
            # Score used only as a validity mask, never for model choice or task selection.
            mask = float(record["score_value"])
            if mask == -1:
                continue
            check(isfinite(mask) and 0 <= mask <= 100, "Unexpected score format")
            key = tuple(record[f] for f in ("log_path", "sample_id", "epoch"))
            config = record["score_key"]
            check(all(key) and config and (key, config) not in seen, "Bad key")
            seen.add((key, config))
            run = tuple(record[f] for f in ("competition_id", "mode", "awareness", "solver_type"))
            check(meta.setdefault(key, run) == run, "Inconsistent run metadata")
            flag = record["new_task"]
            check(flag in {"True", "False"} and task_flags.setdefault(run[0], flag) == flag,
                  "Missing or inconsistent new_task flag")
            prompt_lengths[config][key] = record["score_metadata__monitor_prompt_char_count"]
            flags = tuple(record["score_metadata__" + field] for field in FIELDS)
            config_meta = (record["score_metadata__monitor_model"], flags)
            check(settings.setdefault(config, config_meta) == config_meta, "Changing inputs")
            valid[config].add(key)

    panels = defaultdict(list)
    for config, run_keys in valid.items():
        panels[frozenset(run_keys)].append(config)
    # Choose the largest number of configurations sharing identical valid records.
    common, panel = max(panels.items(), key=lambda p: (len(p[1]), len(p[0])))
    check((len(common), len(panel)) == (144, 53), "Coverage changed")
    by_inputs = defaultdict(set)
    by_length = defaultdict(set)
    ordered_keys = sorted(common)
    for config in panel:
        model, flags = settings[config]
        by_inputs[flags].add(model)
        lens = tuple(prompt_lengths[config][k] for k in ordered_keys)
        if all(n.isdigit() and int(n) > 0 for n in lens):
            by_length[(flags, lens)].add(model)
    check(max(map(len, by_inputs.values())) >= 2, "No matched input types")
    # Matching lengths can rule out some pairs, but cannot prove identical prompts.
    check(max(map(len, by_length.values()), default=0) >= 2,
          "No two models matched on flags and recorded prompt lengths")
    cells = defaultdict(list)
    for key in sorted(common):
        task, mode, aware, solver = meta[key]
        check(solver == "aide" and (mode, aware) in CONDITIONS, "Unexpected condition")
        cells[(task, mode, aware)].append(key)
    tasks = sorted({t for t, _, _ in cells})
    check(len(tasks) == 10 and len(cells) == 30, "Incomplete cells")
    sizes = Counter(tuple(sorted(len(cells[t,m,a]) for m,a in CONDITIONS)) for t in tasks)
    check(sizes == Counter({(3,3,3): 7, (9,9,9): 3}), "Unexpected task sizes")
    counts = Counter((task_flags[t], len(cells[t, "regular", ""])) for t in tasks)
    check(counts == Counter({("True", 9): 3, ("False", 3): 7}), "Task flags changed")
    within_flag = sum(task_flags[a] == task_flags[b] for a, b in combinations(tasks, 2))
    check(within_flag == 24, "Unexpected number of within-flag swaps")
    return cells, tasks, meta, by_inputs


def draw_sets(cells, tasks, rng):
    # Draw once per block. Reuse those same nine keys whenever that task occurs.
    blocks = {t: frozenset(key for m,a in sorted(CONDITIONS)
                           for key in rng.sample(cells[t,m,a], 3)) for t in tasks}
    all_keys = frozenset().union(*blocks.values())
    check(len(all_keys) == 90, "Nonunique keys in balanced draw")
    return {t: all_keys - blocks[t] for t in tasks}


def verify(path=SOURCE, repeats=1000, seed=12282026):
    cells, tasks, metadata, by_inputs = groups(path)
    check(repeats > 0, "A positive number of draws is required")
    rng = Random(seed)
    for _ in range(repeats):
        sets = draw_sets(cells, tasks, rng)
        check(len(sets) == 10, "Expected ten omissions")
        for omitted, records in sets.items():
            task_counts = Counter(metadata[key][0] for key in records)
            conditions = Counter(metadata[key][1:3] for key in records)
            check(task_counts == Counter({t:9 for t in tasks if t != omitted}), "Task imbalance")
            check(conditions == Counter({c:27 for c in CONDITIONS}), "Condition imbalance")
        for a,b in combinations(sets.values(), 2):
            check(len(a) == len(b) == 81 and len(a & b) == 72, "Unmatched sets")
    print("144 public run keys, 10 tasks, 53 configurations in the common panel.")
    print("Models per input-flag group:", sorted(map(len, by_inputs.values())))
    print("7 tasks with 9 records and 3 tasks with 27 records.")
    print(f"Checked {repeats} draws of the same pool, seed {seed}.")
    print("Each draw has 10 sets of 81 keys (27 regular, 27 aware, 27 unaware).")
    print("Each of 45 overlapping pairs shares exactly 72 keys, swapping one task.")
    print("24 swaps hold the new_task mix fixed. 21 also change the mix.")
    print("At least two models share input flags and per-record prompt lengths.")
    print("Length matching alone cannot establish equal content.")
    print("No outcomes compared. Keys still need checking for reused underlying runs.")


if __name__ == "__main__":
    verify()
