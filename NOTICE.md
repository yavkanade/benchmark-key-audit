# Attribution and scope

**Irek** · Benchmark Key Audit

AI was heavily used in the development of this software.

The MIT license covers the original software and documentation. Third-party benchmark material and archived results retain their respective terms. The included offline example encodes equality relations, IDs, answer letters and recorded predictions. Question text, option text, model explanations and full datasets are omitted.

- Wang et al., [MMLU-Pro](https://arxiv.org/abs/2406.01574). [September 2024 release](https://huggingface.co/datasets/TIGER-Lab/MMLU-Pro/commit/73713573382960a0c4288f612ce409427e5e76ff) and [January 2026 release](https://huggingface.co/datasets/TIGER-Lab/MMLU-Pro/tree/527feea0afed1de15a8c115abf7be4c912123315).
- [leafspark/MMLU-Pro-Results](https://huggingface.co/datasets/leafspark/MMLU-Pro-Results/tree/a257218df826a184c0b76a301fcb18562355ada8) provided the archived health and law predictions. Names refer to the runs as recorded there.
- The [MMLU-Pro change log](https://huggingface.co/datasets/TIGER-Lab/MMLU-Pro/raw/main/README.md) documents the July 2024 correction to item 6392 and the September 2024 correction to item 1289. Both precede the two official keys used for rescoring.
- The screening direction was informed by [Inspect Evals](https://github.com/UKGovernmentBEIS/inspect_evals/tree/4a585c76ec67397e99b6331ef4aad1dd2060bb74) and the [uncertainty census](https://github.com/raina-sid/inspect-evals-uncertainty/blob/34e5e21839126bdf8b0cd25bd105556418ac6eb0/census/RESULTS.md). This tool is independent of those projects.

The calculation tests scoring sensitivity on matched records. It cannot decide which answer is substantively correct or reconstruct the policy used for any published leaderboard.
