# The same 19-answer gap under both keys

**Irek** · Evaluation engineering case study · 17 December 2026

[Explore the margins](https://yavkanade.github.io/benchmark-key-audit/case-study/) · [One-page PDF](../docs/case-study/answer-key-audit.pdf) · [Numerical evidence](evidence.json) · [Source manifest](sources.json)

OpenChat 3.5 trailed Yi-6B by **19 correct answers** on 4,920 matched MMLU items. Applying every proposed answer change gave each run 37 more correct answers. The gap stayed at 19.

What if reviewers accept only some of the changes? With the predictions fixed, the difference can range from **−45 to +7**. The positive margin is an attainable scenario. The two complete keys both favor Yi-6B. No reviewer selected a mixed key in this study.

| Archived five-shot run | Original answers | All 98 proposals | Change |
|---|---:|---:|---:|
| OpenChat 3.5 | 3,126 | 3,163 | +37 |
| Yi-6B | 3,145 | 3,182 | +37 |
| OpenChat minus Yi | **−19** | **−19** | **0** |

## Check the arithmetic

Count a correct answer as one point. A single key change can transfer a point from one run to the other, moving the margin by two. A change that helps both runs equally leaves their margin alone.

| Margin change if applied | −2 | −1 | 0 | +1 | +2 |
|---|---:|---:|---:|---:|---:|
| Proposed edits | 8 | 10 | 61 | 12 | 7 |

```text
original        3126 − 3145                   = −19
all proposals   −19 − 2×8 − 10 + 12 + 2×7    = −19
minimum         −19 − 2×8 − 10                = −45
maximum         −19 + 12 + 2×7                =  +7
```

For example, the seven +2 changes and five +1 changes give a tie. One more +1 gives OpenChat a one-answer lead. This is a way to check the calculation. Reviewers should judge each answer on its merits.

## How much depends on the sample?

Ten runs yield 45 pairwise comparisons. In the broadest sample, **44 keep the same strict order under every permitted key**. Only OpenChat 3.5 versus Yi-6B can reach a tie or switch order. The top run, Gemma-7B, leads by at least 16 answers in that sample.

Each row below holds predictions fixed within the selected sample. Tied option scores are resolved by taking the first maximum unless excluded. Exclusion removes a question if **any** of the ten runs ties for its highest score. An overlap is a normalized question stem shared with either pinned MMLU-Pro version.

| Sample | Items | Edits | Pairs already settled | Simple screen | Minimum fixed list |
|---|---:|---:|---:|---:|---:|
| All matched items, first maximum | 4,920 | 98 | 44/45 | 68 | **37** |
| Exclude ties | 3,703 | 67 | 45/45 | 39 | **0** |
| Exclude overlap, first maximum | 2,397 | 43 | 41/45 | 28 | **26** |
| Exclude overlap and ties | 2,064 | 37 | 42/45 | 22 | **19** |
| Also exclude flagged truncation | 1,954 | 37 | 44/45 | 22 | **10** |
| Exclude overlap and ties, apply only letter-coded changes | 2,064 | 25 | 44/45 | 15 | **7** |

**Simple screen** keeps every edit that can change any pair’s margin. **Minimum fixed list** counts the fewest item decisions that settle every order, including ties, when the list must be chosen before seeing the decisions. Both counts assume that each disputed item can independently take its original or proposed answer, with all other labels unchanged. They measure neither review time nor cost.

Three details matter when interpreting the table.

- **Selection.** The [MMLU-Pro construction procedure](https://arxiv.org/pdf/2406.01574#page=4) removes questions that more than four of eight models answer correctly. The filter includes Gemma-7B and Yi-6B. With ties excluded, mean original accuracy over the ten runs is 84.48% on the 2,064 retained items and 49.84% on the 1,639 overlapping items. Removing overlaps changes difficulty.
- **Context.** The archive records five examples per run, yet Phi-2 flags truncation on 110 of the 2,064 questions. None is a proposed edit. Removing those questions still moves the starting margins and reduces the fixed list from 19 to 10. This check does not isolate the effect of truncation on model behavior.
- **Which runs set the denominator.** On the 2,064-item sample, OpenChat 3.5 versus Qwen1.5-7B moves from −4 to +1. If we exclude ties only for these two runs while keeping the overlap exclusion, 247 more questions qualify. The margin then moves from −17 to −15, with a possible range of −24 to −8. This is a separate two-run comparison.

The initial masked comparison used the 2,064-item subset to avoid reusing question stems from an earlier MMLU-Pro exercise. Run names were available during archive selection. The 4,920-item example, exact review lists and broader sensitivity checks came from follow-up analysis of the same archives. No independent model trials or expert adjudication took place.

## What the review lists mean

On the **2,064-item** sample the answer depends on the task.

- **Pick first place.** No extra reviews are needed within the two-label model. Gemma-7B leads by at least five. If any of the four options can instead be correct on each disputed item, Yi-6B can finish two ahead of Gemma-7B.
- **Confirm the order under all proposed answers.** Nine particular edits suffice if reviewers uphold all nine. Reverting any one of them, with all others accepted, changes at least one pair outcome. If a reviewer disagrees, recalculate before stopping.
- **Settle every pair regardless of review outcomes.** The minimum fixed list has 19 items. The simple screen already reduces 37 proposals to 22. The exact check removes three more. This is a retrospective calculation with no measured labor savings.

The bounds do not cover unflagged label errors, arbitrary item weights, linked decisions, changed prompts, or new predictions. Correctness of the proposed answers remains an open question. None of the reported subsets estimates overall MMLU performance.

## Replay without a network connection

From the repository root, with Python 3.11 or newer, run

```sh
python -m case_study.replay
python -m case_study.replay --json
python -m unittest discover -s tests -v
```

The first command prints the margin check and sensitivity table. The JSON output adds all pair bounds, fixed lists and examples showing why each listed item matters. The compact [evidence](evidence.json) contains original correct counts and per-edit changes in correctness for each run. It omits prompts, candidate answers, predictions and raw logs. Run IDs follow [sources.json](sources.json). R05 is the original OpenChat 3.5 run, distinct from the January update R02. R09 is Yi-6B and R07 is Qwen1.5-7B. Item IDs combine the subject name and the one-based position in its Redux file.

### Why the list is minimal

For each pair, start with the original score difference. Add all negative changes for the minimum and all positive changes for the maximum. Each bound can be attained for that pair because the item decisions are free to vary. Two pairs can require different decisions to reach their extremes.

The replay computes reachable integer margins for the other items while holding one edit aside. If switching that edit can change a tie, win or loss, two admissible assignments exist that differ only in that edit. Any fixed list omitting it fails on one of them. Conversely, each unlisted edit leaves every outcome unchanged for every setting of the others. Changing those edits one at a time leaves the order fixed. The union of the decisive items is therefore necessary and sufficient. This argument concerns a list chosen in advance. Flexible review sequences can stop earlier.

Each entry under `witnesses` names a pair and the other edits to accept, with all unlisted proposals left at their original values. The two margins show what happens when the target edit alone changes. A non-null `confirmed_if_upheld` records a separately checked conditional list. Null means the single-reversion test alone did not establish sufficiency.

## Rebuild from public sources

A full rebuild uses PyArrow and 630 pinned source files, approximately 226 MB. The optional fetch verifies SHA-256, caches each file and resumes from verified files. No model inference or API key is required.

```sh
python -m pip install ".[parquet]"
python -m case_study.rebuild --fetch
python -m case_study.rebuild
```

Use `--cache DIRECTORY` to reuse an existing cache. The rebuild checks original correctness against the archive, runs the repository scoring engine and verifies the numerical evidence for every sample.

Starting from 5,700 reviewed items across 57 subjects, we excluded 220 without a unique exact original match, 76 repeated prompts, 254 with other annotation types, five unresolved replacements and 225 without unique matches in all ten archives. The 4,920 remaining items include 98 proposed changes. The join requires identical questions and ordered options within subject, agreement on the old key, identical recorded full prompts across runs and four finite candidate scores. The archive's first maximum reproduces its original correctness flag. Matching prompt text does not guarantee identical tokenized context.

Only `ok` and `wrong_groundtruth` annotations enter the analysis. Proposed labels are read as A–D or zero-based indices 0–3, including integral decimals. Ambiguous numeric replacements are excluded. For the overlap check alone, stems undergo Unicode NFKC normalization, case folding and removal of nonalphanumerics. This cannot rule out paraphrases.

## Attribution

[Original MMLU](https://huggingface.co/datasets/cais/mmlu) · [Gema et al., Are We Done with MMLU?](https://aclanthology.org/2025.naacl-long.262/) · [MMLU-Redux 2.0](https://huggingface.co/datasets/edinburgh-dawg/mmlu-redux-2.0) · [Open LLM Leaderboard Archive](https://huggingface.co/open-llm-leaderboard-old) · [MMLU-Pro](https://huggingface.co/datasets/TIGER-Lab/MMLU-Pro)

The comparisons use existing public annotations and archived scores. See [source credits and terms](../NOTICE.md) and the [MIT license](../LICENSE). AI was heavily used in the development of this case study, code and checks.
