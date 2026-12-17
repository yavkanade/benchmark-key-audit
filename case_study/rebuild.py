import argparse
import json
import math
import re
import time
import unicodedata
import urllib.request
from benchmark_key_audit import audit
from benchmark_key_audit.formats import digest, encode, save
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
BASE = Path(__file__).resolve().parent
LETTERS = "ABCD"
def verify(cache, inputs, fetch):
    def check(name):
        meta = inputs[name]
        if not re.fullmatch(r"[\w.-]+\.(?:parquet|arrow)", name) or not meta["url"].startswith(
            "https://huggingface.co/datasets/"
        ):
            raise ValueError(f"Unexpected input {name}")
        path = cache / name
        if path.exists() and digest(path) == meta["sha256"]:
            return
        if not fetch:
            raise ValueError(f"Missing or changed file {name}. Use --fetch to populate the cache.")
        req = urllib.request.Request(meta["url"], headers={"User-Agent": "benchmark-key-audit/case-study"})
        for attempt in range(4):
            try:
                with urllib.request.urlopen(req, timeout=90) as response:
                    raw = response.read(meta["size"] + 1)
                break
            except OSError:
                if attempt == 3:
                    raise
                time.sleep(2**attempt)
        if len(raw) != meta["size"] or sha256(raw).hexdigest() != meta["sha256"]:
            raise ValueError(f"Source verification failed for {name}")
        save(path, raw)
    with ThreadPoolExecutor(max_workers=4) as workers:
        list(workers.map(check, inputs))
def stem(text):
    return "".join(ch for ch in unicodedata.normalize("NFKC", text).casefold() if ch.isalnum())
def render(row):
    return row["question"] + "\n" + "".join(f"{c}. {s}\n" for c, s in zip(LETTERS, row["choices"])) + "Answer:"
def proposed(row):
    if row["error_type"] == "ok":
        return row["answer"], "unchanged"
    if row["error_type"] != "wrong_groundtruth":
        return None, "other_annotation"
    code = str(row["correct_answer"]).strip()
    if code in tuple(LETTERS):
        return LETTERS.index(code), "letter"
    if re.fullmatch(r"[0-3](?:\.0+)?", code):
        i = int(code[0])
        if all(j == i or opt.strip() not in (str(i), code) for j, opt in enumerate(row["choices"])):
            return i, "index"
    return None, "unresolved"
def archive(path):
    import pyarrow.parquet as pq
    result = defaultdict(list)
    columns = ["example", "full_prompt", "predictions", "metrics", "truncated", "num_effective_few_shots"]
    for row in pq.read_table(path, columns=columns).to_pylist():
        result[row["example"]].append(row)
    return result
def build(cache, manifest):
    import pyarrow as pa
    import pyarrow.parquet as pq
    models = sorted(manifest["runs"])
    inputs = manifest["inputs"]
    overlap = {
        stem(q)
        for name in inputs
        if name.startswith("mmlupro_")
        for q in pq.read_table(cache / name, columns=["question"])[0].to_pylist()
    }
    originals = defaultdict(list)
    count = Counter()
    for r in pq.read_table(cache / "original.parquet").to_pylist():
        originals[r["subject"], r["question"], tuple(r["choices"])].append(r["answer"])
        count[render(r)] += 1
    reviews = {}
    for name in sorted(inputs):
        if name.startswith("redux__"):
            table = pa.ipc.open_stream((cache / name).read_bytes()).read_all()
            reviews[Path(name).stem[7:]] = table.select(
                ["question", "choices", "answer", "error_type", "correct_answer"]
            ).to_pylist()
    repeated = Counter(render(r) for subject in reviews.values() for r in subject)
    rows, excluded = [], Counter()
    for subject, review in reviews.items():
        logs = {m: archive(cache / f"{m}__{subject}.parquet") for m in models}
        for pos, r in enumerate(review, 1):
            key, kind = proposed(r)
            prompt = render(r)
            old = r["answer"]
            sig = subject, r["question"], tuple(r["choices"])
            if originals[sig] != [old]:
                excluded["original_match"] += 1
            elif count[prompt] != 1 or repeated[prompt] != 1:
                excluded["repeated_prompt"] += 1
            elif key is None:
                excluded[kind] += 1
            elif any(len(logs[m].get(prompt, [])) != 1 for m in models):
                excluded["archive_match"] += 1
            else:
                uid = f"{subject}-{pos:03d}"
                records = [logs[m][prompt][0] for m in models]
                if len({x["full_prompt"] for x in records}) != 1:
                    raise ValueError(f"Different full prompts on {uid}")
                chosen, tied, truncated = [], [], []
                for code, x in zip(models, records):
                    vals = x["predictions"]
                    if len(vals) != 4 or not all(map(math.isfinite, vals)) or x["num_effective_few_shots"] != 5:
                        raise ValueError(f"Unexpected candidate scores or shot count on {uid}")
                    idx = vals.index(max(vals))
                    if x["metrics"]["acc"] != (idx == old):
                        raise ValueError(f"Archived correctness mismatch on {uid}")
                    chosen.append(idx)
                    if vals.count(vals[idx]) > 1:
                        tied.append(code)
                    if any(x["truncated"]):
                        truncated.append(code)
                rows.append(
                    {
                        "id": uid,
                        "question": r["question"],
                        "options": r["choices"],
                        "old": old,
                        "new": key,
                        "picks": chosen,
                        "tied": tied,
                        "truncated": truncated,
                        "overlap": stem(r["question"]) in overlap,
                        "kind": kind,
                    }
                )
    def item(r):
        return {k: r[k] for k in ("id", "question", "options")}
    report = audit(
        [dict(item(r), answer=LETTERS[r["old"]]) for r in rows],
        [dict(item(r), answer=LETTERS[r["new"]]) for r in rows],
        {c: [dict(item(r), pred=LETTERS[r["picks"][i]]) for r in rows] for i, c in enumerate(models)},
    )
    pool = [r for r in rows if not r["overlap"]]
    screened = [r for r in pool if not r["tied"]]
    def compact(group, letters_only=False):
        base = [sum(r["picks"][i] == r["old"] for r in group) for i in range(len(models))]
        edits = [r for r in group if r["old"] != r["new"] and (not letters_only or r["kind"] == "letter")]
        changes = {r["id"]: [int(p == r["new"]) - int(p == r["old"]) for p in r["picks"]] for r in edits}
        return {"n": len(group), "before": base, "changes": changes}
    samples = {
        "all": compact(rows),
        "untied": compact([r for r in rows if not r["tied"]]),
        "distinct": compact(pool),
        "screened": compact(screened),
        "untruncated": compact([r for r in screened if not r["truncated"]]),
        "letters": compact(screened, True),
        "pair": compact([r for r in pool if not set(r["tied"]) & {"R05", "R07"}]),
    }
    main = samples["all"]
    for i, score in enumerate(report["scoring"]["singles"]):
        old_total = main["before"][i]
        revised = old_total + sum(v[i] for v in main["changes"].values())
        if (score["name"], score["n"], score["before"], score["after"]) != (models[i], len(rows), old_total, revised):
            raise ValueError("Audit and projected totals disagree")
    if report["release"]["key_changes"] != len(main["changes"]):
        raise ValueError("Rekey count mismatch")
    def four_way(r):
        a, b = r["picks"][models.index("R01")], r["picks"][models.index("R09")]
        allowed = range(4) if r["old"] != r["new"] else [r["old"]]
        return min(int(a == k) - int(b == k) for k in allowed)
    return {
        "runs": models,
        "reviewed": sum(map(len, reviews.values())),
        "excluded": dict(excluded),
        "truncated": dict(Counter(m for r in screened for m in r["truncated"])),
        "four_choice_minimum_R01_R09": sum(map(four_way, screened)),
        "samples": samples,
    }
def main():
    ap = argparse.ArgumentParser(description="Check the archived inputs and reproduce the case study.")
    ap.add_argument("--cache", type=Path, default=BASE / "cache")
    ap.add_argument(
        "--fetch", action="store_true", help="Fetch missing or corrupt inputs from the pinned public revisions"
    )
    ap.add_argument("--write", type=Path, help="Save a separate copy of the reconstructed numerical evidence")
    args = ap.parse_args()
    manifest = json.loads((BASE / "sources.json").read_bytes())
    verify(args.cache, manifest["inputs"], args.fetch)
    result = build(args.cache, manifest)
    output = BASE / "evidence.json"
    if args.write:
        if args.write.resolve() == output.resolve():
            ap.error("Use a different path to avoid overwriting the reference.")
        save(args.write, encode(result))
    if not output.exists() or result != json.loads(output.read_bytes()):
        raise SystemExit("Evidence differs from the reference. Inspect a copy with --write.")
    print(f"Verified {len(manifest['inputs'])} files and reproduced all {len(result['samples'])} samples.")
if __name__ == "__main__":
    main()
