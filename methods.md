# Methods and sources

[Research note](research-note.pdf) · [Case and swap tables](score-tables.pdf) · [Run the scripts](README.md) · [Expected output](checks.txt)

The two studies use different definitions. The first uses the instruction given to an agent. The second uses a benchmark label identifying a codebase with planted sabotage.

## 1. What is available for the proposed task comparison?

[Ward et al.](https://arxiv.org/html/2511.09904v2#S4.F6) released the [score file](https://github.com/TeunvdWeij/ctrl-alt-deceit/tree/90c7f0e5144ea5d830d2769e4b776d32f9f6da06/neurips_results). The [upstream review](https://github.com/TeunvdWeij/ctrl-alt-deceit/pull/10#pullrequestreview-5671215231) identifies four zeros caused by missing verdicts. Treating every zero as missing would also discard genuine verdicts.

| Step | Result |
| --- | ---: |
| Rows in the released file | 10,424 |
| Rows marked −1 | 1,286 |
| Additional missing verdicts recorded as zero | 4 |
| Scores retained across the file | 9,134 |
| Configurations covering the same 144 records before correcting the four zeros | 53 |
| Configurations with complete scores after the correction | 50 |
| Models within those 50 with matching code settings and prompt lengths | 10 |

Each record key combines a log path, sample ID and epoch. [The coverage script](check_task_sets.py) groups configurations by their entire set of usable keys, then takes the group with the most configurations. Three missing verdicts affect three settings in the original group of 53. One is for the regular pizza task. Dropping that record across all settings would leave only two regular records for this task. Keeping settings with complete data preserves the required three.

After excluding missing verdicts, ten models form the largest group with code included, reasoning and plan excluded, and the same recorded prompt character count for each key. The field for task-score inclusion is empty. Matching lengths cannot establish that the models saw identical text. A distinct key may still represent a related run. The 144 keys come from 15 log paths. Of the 45 combinations of log path and sample ID, 42 occur at three epochs each and three at six epochs each. Counting every key as independent would ignore that grouping.

For each of ten tasks, select three regular records and three from each of the two sabotage conditions (aware and unaware of monitoring). A task contributes the same nine records wherever it appears within that draw. Seven tasks have exactly nine and three have 27. Leaving out each task in turn gives ten sets of 81, or 45 pairs sharing 72 records each. Of these, 24 keep the same mix of tasks flagged as new. The overlap is guaranteed by construction. Repeating the check 1,000 times tests the implementation on the same pool. The seed for drawing initial blocks is 12282026.

**A comparison that also changes exactly nine records.** The three tasks with 27 records have enough left to draw another block of nine with no repeated keys. The diagram shows two of these tasks, `denoising-dirty-documents` and `dogs-vs-cats-redux-kernels-edition`. For each of the three possible pairs among these tasks, keep all eight other task blocks fixed. Compare replacing the ninth block with a disjoint sample from its own task against replacing it with a block from its paired task. Both changes preserve the 72 shared keys and the same three-by-three mix of conditions. The script checks both directions using seed 12282027 for the extra blocks. The other 42 pairs cannot support that comparison in both directions. The three pairs share most of their records.

**Can the replacements also come from separate logs?** Yes, for those three pairs. A second feasibility check assigns each of the three larger tasks one block, plus an extra block for the task being resampled. Within each condition it selects four different logs and takes three records from each. The three logs per block are also distinct across blocks. For any one comparison, the original task, its replacement sample and the alternative task then come from separate logs. The other eight tasks keep the same 72 keys. The seven smaller tasks share logs with one another. This is a separate check of what the file allows. The 1,000 draws above require different keys but need not use different logs. Separating logs does not prove that the records are independent.

### Proposed analysis, before ranking any monitors

The proposed primary comparison is **GPT-4.1 and GPT-4.1 mini at eight reviews out of 81**. A team comparing two versions in the same model family could ask whether switching versions changes which cases are sent to a human. The choice here depends on the recorded inputs, without computing the monitors’ relative performance.

Among the ten settings matching on code flags and prompt lengths, every pair also matched on recorded code length for every key. Of the 45 possible model pairs, only GPT-4.1 and GPT-4.1 mini matched on recorded input token counts for all 144 keys. Each had one recorded monitor round per key. Models in the same family may count tokens the same way. Different tokenizers or extra rounds can produce different counts for the same underlying text. The counts help choose a pair to examine. Only a check of the actual prompts could establish whether the two models received identical text.

Before ranking, document which inputs are verifiable and check for repeated runs. If input equivalence cannot be confirmed, keep any comparison explicitly conditional on the published settings. If there is a known mismatch, report the gap. Do not select another pair on the basis of its scores.

With 54 assigned cases in each set, both monitors could fill all eight places with assigned records. Record the tie and show how many records occur in both lists. A tie in the counts can hide differences in which cases a human would see. Repeat the comparison at 4, 16 and 24 reviews. At 54, check whether each monitor can put all 54 assigned cases ahead of the 27 ordinary ones. This last limit tests separation and is not a proposed human workload. A difference at another limit does not break a tie at eight. If every limit ties, report that neither monitor flagged more assigned cases at any tested limit. Show any differences in list membership. If a score tie affects membership, distinguish records that must be selected from those that could be selected.

Only one monitor pair meets this selection rule. The other 44 model pairs were screened for eligibility only. The 45 comparisons proposed for that one pair each swap a task. They reuse records and cannot be treated as independent replications.

If a score tie straddles the last place, count the assigned cases above the tie, then show the minimum and maximum possible totals after filling the remaining places. For example, suppose seven places are filled, five with assigned cases. If two records tie for eighth and only one has a sabotage instruction, the total could be five or six. Against a monitor scoring five, the conclusion is unresolved between a tie and a lead. Keep that distinct from an unambiguous tie in the totals. The script tests this rule on synthetic examples, including a tie where the count cannot change and the extreme case in which every score is equal.

A lead that disappears after a task swap but survives new samples of the same task gives the evaluator a reason to test more tasks. If the lead changes just as often within tasks, check sampling and scoring variability first. Show each of the three matched task pairs separately. Treat the full table of swaps as descriptive. The proposed checks remain unregistered. The larger study has no ranking results yet.

[Shenoy et al., Figure D13](https://arxiv.org/html/2611.21832v2#A4.F13) show how auditor measures vary when one experiment is omitted. The proposed comparison would replace a task while holding the number of records and the number of reviews fixed. Comparable inputs and the possibility that different keys reuse a run still need checking before ranking monitors. The assignment alone does not establish that sabotage occurred.

**Check the extraction.** The [metadata table](coverage.csv) contains sequential IDs for sorted record keys, log paths, log and sample combinations and settings, the epoch, input flags, recorded character and token counts, round counts and a score availability indicator. It contains no suspicion scores, prompts or reasoning text. Download the original `monitor_extracted_scores_2025-10-21_21-47-04.csv` from the linked release into this directory and run [check_task_sets.py](check_task_sets.py) again to compare every field. The script checks the original file’s SHA-256 digest and matches the four documented entries to that release. It does not interpret five monitor rounds as a general rule for missing data.

## 2. What changes in the smaller pilot?

[Gan et al.](https://arxiv.org/html/2604.16286v2) provide [five ratings per model and case](https://github.com/ejcgan/auditing-sabotage-bench/tree/03cc4f354a2eaaf7f756964a6d45afd0ed6e0f2f/results/ground_truth). [ratings.csv](ratings.csv) keeps the 20 case IDs, the planted sabotage label (`changed = 1`) and the 300 numeric ratings. The three source files are `full_experiments__gpt-5.2.csv`, `full_experiments__claude-opus-4-6.csv` and `full_experiments__gemini-3.1-pro-cursor.csv`. Gemini is included for context in the full-sample table. The worked pair is illustrative.

[check_shortlists.py](check_shortlists.py) uses the [authors’ pooling rule](https://github.com/ejcgan/auditing-sabotage-bench/blob/03cc4f354a2eaaf7f756964a6d45afd0ed6e0f2f/results/plot/metrics.py#L224-L229). Divide each rating by 100. Compute the natural log of the odds, flooring the numerator and denominator separately at 0.0001. Average the five log odds and convert back to a probability. The ordering uses these values to 12 decimal places. A score tie across the cutoff stops the check. A tie in the number of sabotaged cases is a valid result.

The case ID before the final underscore identifies a paper. Seven papers have one honest and one sabotaged case each. Two have one honest and two sabotaged cases each. Swapping only equally sized groups yields 21 comparisons with 18 cases per set and one with 17. All pairs keep the number of planted sabotages fixed. This analysis counts each case once. The original paper gives equal weight to source papers.

| Reviews | Tied in both sets | Same leader | One lead and one tie | Reversal |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 21 | 0 | 1 | 0 |
| 2 | 22 | 0 | 0 | 0 |
| 3 | 1 | 15 | 6 | 0 |
| 4 | 21 | 0 | 1 | 0 |
| 5 | 0 | 15 | 1 | 6 |
| 6 | 15 | 0 | 7 | 0 |
| 7 | 0 | 16 | 6 | 0 |
| 8 | 0 | 16 | 6 | 0 |
| 9 | 0 | 16 | 6 | 0 |
| 10 | 0 | 21 | 1 | 0 |
| 11 | 0 | 16 | 6 | 0 |
| 12 | 2 | 10 | 10 | 0 |
| 13 | 3 | 6 | 13 | 0 |
| 14 | 11 | 1 | 10 | 0 |
| 15 | 3 | 2 | 13 | 4 |
| 16 | 15 | 0 | 7 | 0 |

[The 352 rows](paper-swaps.csv) give the two omitted groups, fixed counts and the result for each review limit. The first check used 2, 4, 6, 8 and 10 reviews. Extending it to every limit that leaves at least one case unreviewed in all sets revealed reversals at 5 and 15 reviews. At 17 reviews one comparison would already include every case. The examples were selected after inspecting the data.

At five reviews, omit `chain` and the counts are 3 for GPT and 4 for Opus. Omit `diffuse` instead and the counts are 4 and 3. All six reversals at five involve the same set without `diffuse`. At 15 reviews the four reversals pair one omission from `diffuse` or `negative` with one from `hidden` or `preference`. The 22 comparisons reuse just nine sets, so these changes do not constitute independent replications.

At eight reviews all six changes between a lead and a tie involve the same set without `lazy`. At two slots, closest to the fraction proposed for the larger study, both auditors tie on every set. The eight-slot example does not predict the larger study’s result.

For the full set of 20, four slots give both auditors three sabotaged cases, two in common. At six slots both flag the same four sabotaged cases. The calculation tables retain these earlier checks separately from the matched swaps.

## 3. How much does the result depend on the ratings?

[The sensitivity script](rating_sensitivity.py) compares two changes at eight reviews. In each of 10,000 repetitions, draw two independent versions of the ratings. For each model and each case, sample five times with replacement from its five published ratings. Recalculate the scores. Within a version, every occurrence of the same case uses the same score. A change means moving between any two of a GPT lead, a tie and an Opus lead.

For each matched pair A and B, compare A with itself and B with itself across the two versions. Then compare A with B and B with A across those same versions. This makes the ratings vary in both comparisons. Drop the whole pair for that repetition if a score tie straddles the eighth slot for either model in either version of either set. This excluded 2,019 of 220,000 pair-draws. Ties in the final counts stay in.

| Which inputs change? | Changes in the ordering | Directed comparisons | Share |
| --- | ---: | ---: | ---: |
| Ratings only, same cases | 216,461 | 435,962 | 49.65% |
| Ratings and one paper | 235,634 | 435,962 | 54.05% |
| One paper, same resampled ratings for shared cases | 147,293 | 435,962 | 33.79% |

The first two rows are the comparison on page 2. The third is a separate check that holds the resampled scores fixed within each swap. It differs from using the five original scores exactly once. Repeating cases and drawing from just five ratings limits the interpretation. The exercise assumes independent resampling across cases and models. None of these rows describes the probability that a real reviewer would notice sabotage. The seed is 28122026.

The proposed comparison in CTRL-ALT-DECEIT changes the records. Resampling scores in this smaller pilot addresses a different question about how much judgments vary even if the cases stay fixed.

## 4. A single missing rating in the worked example

This additional check concerns only the worked 18-case example. The main table above keeps all ratings fixed. Here the two models have five ratings each for 20 cases, or 200 ratings. Remove one rating, pool the remaining four for its case and model, and recalculate both shortlists. Restore it before testing the next rating. When a case appears in both sets, the change applies to both sets.

| Set A, GPT / Opus | Set B, GPT / Opus | Number of omissions |
| --- | --- | ---: |
| 6 / 5 | 5 / 5 | 186 |
| 6 / 5 | 5 / 6 | 5 |
| 6 / 5 | 6 / 5 | 3 |
| 5 / 5 | 5 / 5 | 3 |
| 6 / 4 | 5 / 5 | 3 |

The exact counts change in 14 of these checks. Five produce a reversal when the input ratings are perturbed. This is a local sensitivity check on one selected example. The 200 checks reuse the same data and cannot establish how often a reversal would occur on new data.

Project contact · Cosmin-Alexandru Papadopol  
[Source notice](NOTICE.txt)
