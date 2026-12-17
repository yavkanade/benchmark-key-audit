# Attribution and scope

**Irek** · Benchmark Key Audit

AI was heavily used in the development of this software.

The MIT license covers the original software and documentation. Third-party benchmark material and archived results retain their respective terms. The included offline example encodes equality relations, IDs, answer letters and recorded predictions. Question text, option text, model explanations and full datasets are omitted.

- Wang et al., [MMLU-Pro](https://arxiv.org/abs/2406.01574). [September 2024 release](https://huggingface.co/datasets/TIGER-Lab/MMLU-Pro/commit/73713573382960a0c4288f612ce409427e5e76ff) and [January 2026 release](https://huggingface.co/datasets/TIGER-Lab/MMLU-Pro/tree/527feea0afed1de15a8c115abf7be4c912123315).
- [leafspark/MMLU-Pro-Results](https://huggingface.co/datasets/leafspark/MMLU-Pro-Results/tree/a257218df826a184c0b76a301fcb18562355ada8) provided the archived health and law predictions. Names refer to the runs as recorded there.
- The [MMLU-Pro change log](https://huggingface.co/datasets/TIGER-Lab/MMLU-Pro/raw/main/README.md) documents the July 2024 correction to item 6392 and the September 2024 correction to item 1289. Both precede the two official keys used for rescoring.
- The screening direction was informed by [Inspect Evals](https://github.com/UKGovernmentBEIS/inspect_evals/tree/4a585c76ec67397e99b6331ef4aad1dd2060bb74) and the [uncertainty census](https://github.com/raina-sid/inspect-evals-uncertainty/blob/34e5e21839126bdf8b0cd25bd105556418ac6eb0/census/RESULTS.md). This tool is independent of those projects.

The calculation tests scoring sensitivity on matched records. It cannot decide which answer is substantively correct or reconstruct the policy used for any published leaderboard.

## MMLU answer-key case study

**Irek** · Analysis and implementation

- Hendrycks et al., [Measuring Massive Multitask Language Understanding](https://arxiv.org/abs/2009.03300). The original [MMLU test split](https://huggingface.co/datasets/cais/mmlu/tree/c30699e8356da336a370243923dbaf21066bb9fe) supplies questions and initial answers.
- Gema et al., [Are We Done with MMLU?](https://aclanthology.org/2025.naacl-long.262/). [MMLU-Redux 2.0](https://huggingface.co/datasets/edinburgh-dawg/mmlu-redux-2.0/tree/372ea425445d51e1ba1188c56e5e893f8138621f) is credited under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We selected annotations, normalized option codes and derived changes in correctness from proposed revisions.
- The [Hugging Face Open LLM Leaderboard Archive](https://huggingface.co/open-llm-leaderboard-old) provides the ten historical five-shot runs. The two MMLU-Pro snapshots above are used only for overlap checks in this case study.

[The case study’s manifest](case_study/sources.json) lists the public source revisions, run dates, file sizes and checksums. The repository includes derived counts and score changes. The original data, model responses and input texts are not redistributed in the case study. The software license does not relicense third-party material. AI was heavily used in the development of the analysis and code.
