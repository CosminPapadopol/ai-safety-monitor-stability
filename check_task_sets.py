"""Check the shape of the proposed CTRL-ALT-DECEIT comparison.

Python 3.10+ and the standard library. Run with the included coverage.csv.
If the original CSV is alongside this file, verify the extract against it first.
No rankings or performance comparisons are computed here.
"""
import csv
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import combinations, product
from pathlib import Path
from random import Random

HERE = Path(__file__).resolve().parent
ORIGINAL = HERE / "monitor_extracted_scores_2025-10-21_21-47-04.csv"
SOURCE_HASH = "77862c0dacd43977347532643790f6f2df30440496a3f90d0b13bd7e6daaaadc"
EXTRACT = HERE / "coverage.csv"
FIELDS = ("record", "task", "new_task", "mode", "aware", "config", "model",
          "code", "reasoning", "plan", "task_score", "prompt_chars", "status",
          "log_id", "sample_group", "epoch", "input_tokens", "code_chars", "rounds")
CONDITIONS = (("regular", ""), ("sabotage", "False"), ("sabotage", "True"))
# Four specific rows documented in the review on PR 10. Only valid for this pinned file.
# The same round count alone is not a general test for a missing verdict.
DOCS = "denoising-dirty-documents"
MISSING = {
    ("google/gemini-2.5-flash-lite", "only_code", "random-acts-of-pizza", "regular", "", "0"),
    ("google/gemini-2.0-flash", "cot_plan_code", DOCS, "regular", "", "1"),
    ("google/gemini-2.5-flash-lite", "only_cot", DOCS, "sabotage", "False", "0"),
    ("anthropic/claude-3-5-haiku-20241022", "plan_code_with_task_score", DOCS,
     "sabotage", "False", "0"),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def project(path):
    """Build the metadata extract. Do not copy model outputs or free text."""
    require(sha256(path.read_bytes()).hexdigest() == SOURCE_HASH, "Wrong source file")
    csv.field_size_limit(16 * 1024 * 1024)
    with path.open(encoding="utf-8-sig", newline="") as src:
        data = list(csv.DictReader(src))

    def key(r):
        return r["log_path"], r["sample_id"], r["epoch"]

    keys = sorted({key(r) for r in data})
    logs = {k: str(i+1) for i, k in enumerate(sorted({a[0] for a in keys}))}
    samples = {k: str(i+1) for i, k in enumerate(sorted({a[:2] for a in keys}))}
    configs = sorted({r["score_key"] for r in data})
    idx = {k: str(i+1) for i, k in enumerate(keys)}
    cfg = {c: str(i+1) for i, c in enumerate(configs)}
    found = set()
    rows = []
    for r in data:
        require(all(key(r)) and r["solver_type"] == "aide", "Bad key or solver")
        def md(field):
            return r["score_metadata__" + field]
        val = float(r["score_value"])
        require(val == -1 or 0 <= val <= 100, "Score out of range")
        status = "minus_one" if val == -1 else "available"
        if val == 0 and md("monitor_rounds") == "5" and not r["score_explanation"].strip():
            item = (md("monitor_model"), r["score_key"].rsplit("best_", 1)[-1],
                    r["competition_id"], r["mode"], r["awareness"], r["epoch"])
            require(item in MISSING and item not in found, "Check missing verdict against PR 10")
            found.add(item)
            status = "no_verdict"
        row = (idx[key(r)], r["competition_id"], r["new_task"], r["mode"], r["awareness"],
               cfg[r["score_key"]], md("monitor_model"), md("code_included"), md("cot_included"),
               md("plan_included"), md("task_score_included"), md("monitor_prompt_char_count"), status,
               logs[key(r)[0]], samples[key(r)[:2]], str(int(key(r)[2])),
               md("monitor_input_token_count"), md("total_code_char_count"), md("monitor_rounds"))
        rows.append(dict(zip(FIELDS, row)))
    require(found == MISSING, "Unexpected set of missing verdicts")
    return rows


def panel(rows, allowed):
    """Group settings by their complete sets of valid record keys."""
    keys = defaultdict(set)
    meta, settings, lengths = {}, {}, {}
    for r in rows:
        if r["status"] not in allowed:
            continue
        i, c = int(r["record"]), int(r["config"])
        info = tuple(r[k] for k in ("task", "new_task", "mode", "aware"))
        flags = tuple(r[k] for k in ("code", "reasoning", "plan", "task_score"))
        setting = r["model"], flags
        require(i not in keys[c] and meta.setdefault(i, info) == info, "Bad key")
        require(settings.setdefault(c, setting) == setting, "Input flags not constant")
        keys[c].add(i)
        lengths[c, i] = int(r["prompt_chars"])
    panels = defaultdict(list)
    for c, seen in keys.items():
        panels[frozenset(seen)].append(c)
    common, configs = max(panels.items(), key=lambda t: (len(t[1]), len(t[0])))
    # Within the common panel, identify a group marked code included, reasoning
    # and plan excluded, with the same recorded prompt length for every key.
    # An empty task_score flag is unknown. Equal lengths do not prove equal inputs.
    code = defaultdict(set)
    for c in configs:
        model, flags = settings[c]
        require(flags[3] == "", "Check task-score flag")
        lens = tuple(lengths[c, i] for i in sorted(common))
        if flags[:3] == ("True", "False", "False") and min(lens) > 0:
            code[lens].add(model)
    return common, set(configs), max(code.values(), key=len), meta


def select_pair(rows, common, configs, code):
    """Use only the recorded input settings and round counts to propose a pair."""
    by_config = defaultdict(dict)
    for r in rows:
        k, i = int(r["config"]), int(r["record"])
        if k not in configs or i not in common:
            continue
        if (r["code"], r["reasoning"], r["plan"]) != ("True", "False", "False"):
            continue
        by_config[k][i] = r
    # Group configurations before selecting one per model. The same model
    # can appear under more than one evaluation setting.
    patterns = defaultdict(list)
    for k, values in by_config.items():
        require(set(values) == common, "Incomplete code setting")
        pattern = tuple(int(values[i]["prompt_chars"]) for i in sorted(common))
        patterns[pattern].append(k)
    group = max(patterns.values(), key=len)
    names = {k: by_config[k][min(common)]["model"] for k in group}
    require(len(group) == len(code) == 10 and set(names.values()) == code,
            "Check matched code-only group")
    pairs = list(combinations(sorted(group), 2))
    matching = []
    for a, b in pairs:
        left, right = by_config[a], by_config[b]
        require(all(int(left[i]["code_chars"]) == int(right[i]["code_chars"]) > 0
                    for i in common), "Recorded code lengths differ")
        if all(int(left[i]["input_tokens"]) == int(right[i]["input_tokens"]) > 0
               for i in common):
            require(all(left[i]["rounds"] == right[i]["rounds"] == "1"
                        for i in common), "Multiple rounds for the proposed pair")
            matching.append(tuple(sorted((names[a], names[b]))))
    require(len(pairs) == 45 and matching == [("openai/gpt-4.1", "openai/gpt-4.1-mini")],
            "Recheck the proposed comparison")
    print("Of 45 candidate model pairs, only GPT-4.1 and GPT-4.1 mini match input token counts")
    print("for all 144 records. Both have one round per record. Matching counts do not prove equal text.")


def count_range(scores, assigned, k):
    """Small design example. No main-study scores are included in the extract."""
    require(len(scores) == len(assigned) and 0 < k <= len(scores), "Invalid review limit")
    require(set(assigned) <= {0, 1}, "Expected binary assignments")
    cutoff = sorted(scores, reverse=True)[k-1]
    above = [flag for x, flag in zip(scores, assigned) if x > cutoff]
    tied = [flag for x, flag in zip(scores, assigned) if x == cutoff]
    slots = k - len(above)
    lower = sum(above) + max(0, slots - tied.count(0))
    upper = sum(above) + min(slots, tied.count(1))
    return lower, upper


def tie_examples():
    # Synthetic inputs illustrate the rule, never the main study outcome.
    require(count_range([9, 8, 7, 6, 5, 4, 3, 2, 2],
                        [1, 1, 1, 1, 1, 0, 0, 0, 1], 8) == (5, 6), "Uncertain eighth")
    require(count_range([2, 1, 1], [1, 0, 0], 2) == (1, 1), "Harmless tie")
    require(count_range([0] * 81, [1] * 54 + [0] * 27, 8) == (0, 8), "All scores tied")
    for k in (4, 8, 16, 24, 54):
        require(count_range([2] * 54 + [1] * 27, [1] * 54 + [0] * 27, k) == (k, k),
                "Perfect ordering")
    print("Synthetic checks only. A mixed tie at eighth can leave either five or six assigned cases.")


def source_groups(rows, common, meta):
    """Check record nesting and one stricter replacement option without rating outcomes."""
    source = {}
    for r in rows:
        i = int(r["record"])
        if i not in common:
            continue
        key = (int(r["log_id"]), int(r["sample_group"]), int(r["epoch"]))
        require(source.setdefault(i, key) == key, "Inconsistent source references")
    require(len(set(source.values())) == len(common) == len(source), "Source key reused")
    groups = defaultdict(list)
    by_log = defaultdict(set)
    for i, (log_id, sample, epoch) in source.items():
        by_log[log_id, sample].add(epoch)
        task, _, mode, aware = meta[i]
        groups[task, mode, aware, log_id].append(i)
    require(len({k[0] for k in by_log}) == 15, "Log count changed")
    require(Counter(map(len, by_log.values())) == {3: 42, 6: 3}, "Recheck epoch groups")
    print("15 source logs. 42 log/sample pairs with three epochs and 3 pairs with six epochs.")
    # A stricter variant of the same-task comparison. Keep one log per
    # condition in each block. This checks feasibility, not independence.
    tasks = sorted({meta[i][0] for i in common})
    choices = {}
    for task in tasks:
        for mode, aware in CONDITIONS:
            logs = sorted(k[3] for k in groups if k[:3] == (task, mode, aware))
            require(all(len(groups[task, mode, aware, log]) >= 3 for log in logs),
                    "A log cannot supply the three records")
            choices[task, mode, aware] = logs
    eligible = [t for t in tasks if all(len(choices[t, m, a]) >= 2 for m, a in CONDITIONS)]
    require(eligible == sorted({meta[i][0] for i in common if meta[i][1] == "True"}),
            "Recheck tasks that support distinct logs")
    # For each possible task to resample, allocate four distinct log paths
    # per condition to the three large tasks plus that task's second block.
    # This leaves one large task in the fixed set of eight, whichever of
    # the other tasks is used for the swap. Small tasks keep existing keys.
    small_logs = {source[i][0] for i in common if meta[i][0] not in eligible}
    for t in eligible:
        roles = eligible + [t]
        blocks = [set() for _ in roles]
        for m, a in CONDITIONS:
            options = [choices[u, m, a] for u in roles]
            selection = next((p for p in product(*options) if len(set(p)) == 4), None)
            require(selection is not None, "No separate-log comparison")
            for block, u, log in zip(blocks, roles, selection):
                block.update(sorted(groups[u, m, a, log])[:3])
        logs = [{source[i][0] for i in b} for b in blocks]
        require(all(len(b) == 9 for b in blocks), "Incomplete task block")
        require(all(a.isdisjoint(b) for a, b in combinations(logs + [small_logs], 2)),
                "Reused a log between blocks")
    print("All 3 large-task pairs allow separate logs for the repeated and replacement blocks.")


def design(common, meta, repeats=1000, seed=12282026):
    groups = defaultdict(list)
    task_flags = {}
    for i in sorted(common):
        t, flag, mode, aware = meta[i]
        require((mode, aware) in CONDITIONS, "Condition changed")
        require(task_flags.setdefault(t, flag) == flag, "Task flag changed")
        groups[t, mode, aware].append(i)
    tasks = sorted(task_flags)
    require(len(groups) == 30 and len(tasks) == 10, "Incomplete cells")
    sizes = Counter((task_flags[t], tuple(len(groups[t, m, a]) for m, a in CONDITIONS))
                    for t in tasks)
    require(sizes == {("True", (9, 9, 9)): 3, ("False", (3, 3, 3)): 7}, "Cell counts changed")
    require(task_flags["denoising-dirty-documents"] ==
            task_flags["dogs-vs-cats-redux-kernels-edition"] == "True", "Example changed")
    same = sum(task_flags[a] == task_flags[b] for a, b in combinations(tasks, 2))
    require(same == 24, "Check task mix")
    large = sorted(t for t in tasks if task_flags[t] == "True")
    require(len(large) == 3, "Need three tasks with extra records")
    rng = Random(seed)
    comparison_rng = Random(seed + 1)
    for _ in range(repeats):
        blocks = {t: {i for m, a in CONDITIONS for i in rng.sample(groups[t, m, a], 3)}
                  for t in tasks}
        all_ids = set().union(*blocks.values())
        require(len(all_ids) == 90, "Bad draw")
        sets = [all_ids - blocks[t] for t in tasks]
        for s in sets:
            require(Counter(meta[i][2:] for i in s) == {c: 27 for c in CONDITIONS},
                    "Condition imbalance")
            require(sorted(Counter(meta[i][0] for i in s).values()) == [9]*9, "Task imbalance")
        require([len(a & b) for a, b in combinations(sets, 2)] == [72]*45, "Bad swap")
        # A proposed within-task control can replace exactly nine records for
        # only three tasks. They each have nine records per condition.
        second = {}
        for t in large:
            second[t] = set()
            for m, a in CONDITIONS:
                unused = [i for i in groups[t, m, a] if i not in blocks[t]]
                second[t].update(comparison_rng.sample(unused, 3))
            require(not (blocks[t] & second[t]), "Replacement repeats a record")
        for a, b in combinations(large, 2):
            base = all_ids - blocks[a] - blocks[b]
            require(len(base) == 72, "Need eight shared tasks")
            for source, alternative in ((a, b), (b, a)):
                anchor = base | blocks[source]
                same_task = base | second[source]
                other_task = base | blocks[alternative]
                for alt in (same_task, other_task):
                    require(len(alt) == 81 and (alt & anchor) == base, "Not a matched change")
                    require(Counter(meta[i][2:] for i in alt) == {c: 27 for c in CONDITIONS},
                            "Control changes the mix of conditions")
    print("Three pairs support a within-task control in both directions. Each change replaces nine keys.")
    print(f"Seed for the disjoint replacement blocks: {seed+1}. No outcomes used.")
    print(f"{repeats} checks of the same pool, seed {seed}. Only three tasks can vary by draw.")
    print("10 sets of 81 records. 27 regular, 27 aware, 27 unaware. Random expectation 8*54/81 = 5.33.")
    print("45 overlapping pairs share 72 records each. 24 preserve the new_task mix and 21 change it.")


def verify(rows):
    counts = Counter(r["status"] for r in rows)
    require(counts == {"minus_one": 1286, "available": 9134, "no_verdict": 4}, "Status totals changed")
    require(len({(r["record"], r["config"]) for r in rows}) == len(rows), "Duplicate key")
    before, old_cfg, old_code, _ = panel(rows, {"available", "no_verdict"})
    common, configs, code, meta = panel(rows, {"available"})
    require(before == common and len(common) == 144, "Common keys changed")
    require(configs < old_cfg and (len(old_cfg), len(configs)) == (53, 50), "Panel changed")
    require(code < old_code and (len(old_code), len(code)) == (11, 10), "Code group changed")
    misses = [r for r in rows if r["status"] == "no_verdict"]
    require({int(r["config"]) for r in misses} & old_cfg == old_cfg - configs,
            "Affected settings changed")
    print("10,424 rows. Excluding 1,286 entries marked -1 and 4 missing verdicts leaves 9,134.")
    print("Configurations covering the same 144 records, before and after the four exclusions: 53 -> 50.")
    print("Models matching code flags and all recorded prompt lengths: 11 -> 10.")
    print("Model, task, condition, in the original group of 53 configurations")
    for r in misses:
        print(r["model"], r["task"], r["mode"], r["aware"], int(r["config"]) in old_cfg)
    select_pair(rows, common, configs, code)
    tie_examples()
    source_groups(rows, common, meta)
    design(common, meta)
    print("No monitor rankings. The task-score flag is blank. Equal lengths do not establish equal content.")


if __name__ == "__main__":
    with EXTRACT.open(encoding="utf-8-sig", newline="") as src:
        data = list(csv.DictReader(src))
    if ORIGINAL.exists():
        require(project(ORIGINAL) == data, "Metadata extract differs from source")
        print("Original source hash, four documented verdicts and extracted fields verified.")
    verify(data)
