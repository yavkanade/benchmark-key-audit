import argparse
import json
from collections import Counter
from itertools import combinations
from pathlib import Path
ROOT = Path(__file__).resolve().parent
def sign(n):
    return (n > 0) - (n < 0)
def interval(before, shifts):
    return before + sum(min(d, 0) for d in shifts), before + sum(max(d, 0) for d in shifts)
def witnesses(before, effects):
    examples = {}
    for item, change in effects.items():
        reachable = {before: ()}
        for other, delta in effects.items():
            if other != item:
                for value, ids in list(reachable.items()):
                    reachable.setdefault(value + delta, ids + (other,))
        for value, ids in reachable.items():
            if sign(value) != sign(value + change):
                examples[item] = {"other_proposals": ids, "original": value, "proposed": value + change}
                break
    return examples
def compare(sample, i, j):
    base = sample["before"][i] - sample["before"][j]
    effects = {k: row[i] - row[j] for k, row in sample["changes"].items() if row[i] != row[j]}
    after = base + sum(effects.values())
    lo, hi = interval(base, effects.values())
    return {"original": base, "proposed": after, "minimum": lo, "maximum": hi, "effects": effects}
def summarize(sample, runs):
    if len(set(runs)) != len(runs) or len(runs) < 2 or len(sample["before"]) != len(runs):
        raise ValueError("Expected one starting score per unique run")
    if any(len(row) != len(runs) or any(v not in (-1, 0, 1) for v in row) for row in sample["changes"].values()):
        raise ValueError("Expected one correctness delta per run and item")
    pairs, required, necessary, informative = {}, {}, set(), set()
    for i, j in combinations(range(len(runs)), 2):
        name = runs[i] + "-" + runs[j]
        pair = pairs[name] = compare(sample, i, j)
        changes = pair["effects"]
        informative.update(changes)
        if sign(pair["minimum"]) != sign(pair["maximum"]):
            for key, evidence in witnesses(pair["original"], changes).items():
                required.setdefault(key, dict(pair=name, **evidence))
            y = pair["proposed"]
            necessary.update(k for k, v in changes.items() if sign(y - v) != sign(y))
    confirmed = True
    for p in pairs.values():
        y = p["proposed"]
        lo, hi = interval(y, [-v for k, v in p["effects"].items() if k not in necessary])
        confirmed &= sign(lo) == sign(hi) == sign(y)
    return {
        "n": sample["n"],
        "edits": len(sample["changes"]),
        "simple_screen": len(informative),
        "settled": sum(sign(p["minimum"]) == sign(p["maximum"]) for p in pairs.values()),
        "fixed_list": sorted(required),
        "witnesses": required,
        "pairs": pairs,
        "confirmed_if_upheld": sorted(necessary) if confirmed else None,
    }
def main():
    ap = argparse.ArgumentParser(description="Replay the MMLU answer-key case study without network access.")
    ap.add_argument("--json", action="store_true", help="Print all pairs, review lists and decisive assignments")
    args = ap.parse_args()
    evidence = json.loads((ROOT / "evidence.json").read_bytes())
    samples, runs = evidence["samples"], evidence["runs"]
    result = {
        k: summarize(samples[k], runs) for k in ["all", "untied", "distinct", "screened", "untruncated", "letters"]
    }
    pair = compare(samples["pair"], runs.index("R05"), runs.index("R07"))
    if args.json:
        print(json.dumps({"samples": result, "pair_only_R05_R07": pair}, indent=2, sort_keys=True))
        return
    headline = result["all"]["pairs"]["R05-R09"]
    print("OpenChat 3.5 minus Yi-6B, in correct answers")
    print("Original {original:+d}    Proposed {proposed:+d}    Range [{minimum:+d}, {maximum:+d}]".format(**headline))
    hist = Counter(headline["effects"].values())
    hist[0] = result["all"]["edits"] - sum(hist.values())
    print("Changes by effect   " + "   ".join(f"{i:+d} = {hist[i]}" for i in range(-2, 3)))
    print(f"{'Sample':14} {'Items':>6} {'Edits':>6} {'Settled':>9} {'Simple':>7} {'Fixed':>6}")
    for key, report in result.items():
        print(
            f"{key:14} {report['n']:6} {report['edits']:6} {report['settled']:6}/45 "
            f"{report['simple_screen']:7} {len(report['fixed_list']):6}"
        )
    print(
        "OpenChat 3.5 minus Qwen1.5-7B, pair-only exclusion "
        "{original:+d} to {proposed:+d}, range [{minimum:+d}, {maximum:+d}]".format(**pair)
    )
if __name__ == "__main__":
    main()
