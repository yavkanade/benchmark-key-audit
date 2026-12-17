# Benchmark Key Audit

**Irek** · Python 3.11+ · Runs offline

Check whether a benchmark score changed because the answer key changed. Compare two multiple-choice releases, find inconsistent keys in archived runs, and grade each prediction against both releases.

[Open the interactive demo](https://yavkanade.github.io/benchmark-key-audit/) · [Download v0.1.0](https://github.com/yavkanade/benchmark-key-audit/releases/tag/v0.1.0) · [Source credits](NOTICE.md)

## Case study · The same 19-answer gap under both keys

On 4,920 matched MMLU questions, OpenChat 3.5 finished 19 answers behind Yi-6B. Applying all 98 proposed corrections left the gap unchanged. What if a reviewer accepts only some of them?

```text
OpenChat 3.5 minus Yi-6B    Original   All proposals   Possible range
Correct answers                 −19             −19      −45 to +7
```

The range assumes that each disputed item can keep its original label or take its proposed replacement. **Both complete keys favor Yi-6B.** A positive margin is possible under a mixed key. Excluding questions where any of the ten archived runs tied for its highest option score changes the range to **−38 to −10** on 3,703 items.

[Explore the calculation](https://yavkanade.github.io/benchmark-key-audit/case-study/) · [Methods and sensitivity results](case_study/) · [One-page PDF](docs/case-study/answer-key-audit.pdf)

Run `python -m case_study.replay` from the repository root to check the results offline using Python 3.11+. AI was heavily used in the development of this case study and its checks.

## Try the MMLU-Pro example

From the extracted project folder, run

```sh
python -m benchmark_key_audit demo --html audit.html --json audit.json
```

Open `audit.html` in a browser. Select a model pair, switch between archived key conflicts, or filter the item log. The demo runs without installation, external scripts, API keys or network access. Its inputs preserve the exact comparisons while omitting the original questions and responses.

### One question, ten identical predictions

On item **6392**, all ten [archived runs](https://huggingface.co/datasets/leafspark/MMLU-Pro-Results/tree/a257218df826a184c0b76a301fcb18562355ada8) selected B. Eight records stored B as the key and two stored D. The authors [documented the correction](https://huggingface.co/datasets/TIGER-Lab/MMLU-Pro/raw/main/README.md) in July 2024. The archive also contains conflicting keys on item 1289. Both corrections precede the two releases compared below.

### What a version comparison changes

Of 12,032 shared IDs, 173 answer letters differ between September 2024 and January 2026.

| Explanation | Items |
|---|---:|
| Same keyed answer text moved to another position | 151 |
| Key changed with identical question and ordered options | 14 |
| Other changes to the input and the key | 8 |

Exactly 11,387 inputs match across the two official releases. For the model pair below, 1,744 health and law items also have matching inputs and valid stored predictions for both models. Thirteen of the 14 key changes are in that subset.

| Archived run | Earlier key | Later key | Gained | Lost | Change |
|---|---:|---:|---:|---:|---:|
| GPT-4o-mini | 862 | 872 | 11 | 1 | +0.573 pp |
| Mistral-Large-2407 | 1,034 | 1,042 | 10 | 2 | +0.459 pp |

All 45 pairwise comparisons kept the same order under both missing-prediction policies. Each pair has its own matched denominator. This is a check of stored answers in two subjects. It gives no estimate of training progress or overall leaderboard movement.

## Compare your own files

```sh
python -m benchmark_key_audit compare old.jsonl new.jsonl --run first=first.jsonl --run second=second.jsonl --html audit.html --json audit.json
```

Run without `--run` to compare releases alone. Repeat a name for disjoint files in the same run. A run directory loads its `*_result.json` files recursively. Each file can also be a JSON array or JSON Lines. For Parquet, install the optional extra with `python -m pip install ".[parquet]"`. Installation also provides the `benchmark-key-audit` command.

Each release row follows this format.

```json
{"question_id":12,"question":"Which value is even?","options":["3","4","7"],"answer":"B"}
```

A run row must include the actual input seen by that run.

```json
{"question_id":12,"question":"Which value is even?","options":["3","4","7"],"answer":"A","pred":"B"}
```

The optional `answer` on a run is its historical key. The selected answer is `pred`. The tool never infers correctness from a natural-language explanation.

- IDs are unique per release or run. Integer and string IDs remain distinct. The aliases `id`, `choices` and `prediction` are supported.
- Use 2–26 ordered, nonempty string choices and single uppercase letters. A zero-based `answer_index` is also accepted. Conflicting key fields are flagged. A bad official key excludes the row from rescoring. A bad archived key cannot override the official keys.
- A row must match exactly on ID, question and ordered choices. Text is compared as decoded Unicode without normalization. The separate movement diagnostic allows outer question whitespace and an exact permutation of unique choices when the same text stays correct. These input changes are never rescored.
- `--missing drop` excludes missing and invalid predictions. `--missing incorrect` treats them as incorrect on both keys. An absent row or a mismatched prompt is always excluded.
- A strict rank reversal requires margins of opposite signs. Ties and zero overlap are separate outcomes. A zero denominator produces no percentage estimate.
- `--fail-on rekey`, `conflict`, `change` or `warning` exits with status 1 for the selected condition. Exit 2 indicates an input or command error. Output files include item IDs, run labels, answer letters and file digests. Keep private IDs and labels in mind before sharing. Output paths are replaced atomically.

## Reproduce from the public files

Use a fresh environment in the source folder. These commands install the optional dependencies, fetch about 47 MB once, verify 22 SHA-256 digests, compare the original records with the compressed demo, and independently recompute the counts in DuckDB.

```sh
python -m pip install ".[verify]"
python example/reproduce.py --fetch
python -m benchmark_key_audit demo --json audit.json
python example/independent_check.py audit.json
python -m benchmark_key_audit demo --missing incorrect --json alternative.json
python example/independent_check.py alternative.json
python -m unittest discover -s tests -v
```

Omit `--fetch` for an offline verification against cached files. Both verification scripts accept `--cache DIRECTORY`. The compact demo uses per-item equality tokens for question and option strings. The raw and compact audits must agree exactly before the demo can be rebuilt. Source URLs and digests are in [example/sources.json](example/sources.json).

AI was heavily used in the development of this software. See [source credits and scope](NOTICE.md) and the [MIT license](LICENSE).
