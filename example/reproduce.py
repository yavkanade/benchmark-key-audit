import argparse
import gzip
import hashlib
import json
import sys
import urllib.request
from pathlib import Path
BASE = Path(__file__).resolve().parent
ROOT = BASE.parent
sys.path.insert(0, str(ROOT))
from benchmark_key_audit import audit
from benchmark_key_audit.cli import demo
from benchmark_key_audit.formats import digest, records, save
def verify(folder, fetch=False):
    meta = json.loads((BASE / "sources.json").read_bytes())
    for name, rec in meta.items():
        if Path(name).name != name or not rec["url"].startswith("https://huggingface.co/datasets/"):
            raise ValueError("unexpected source")
        p = folder / name
        if not p.exists() and fetch:
            req = urllib.request.Request(rec["url"], headers={"User-Agent": "benchmark-key-audit/0.1"})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read(10_000_001)
            if hashlib.sha256(data).hexdigest() != rec["sha256"]:
                raise ValueError("download verification failed for " + name)
            save(p, data)
        if not p.is_file() or digest(p) != rec["sha256"]:
            raise ValueError("missing or different source file " + name)
    return meta
def load(folder, meta):
    def subset(path, run):
        keep = ["question_id", "question", "options", "answer", "answer_index"] + (["pred"] if run else [])
        return [{k: r[k] for k in keep} for r in records(path)]
    a, b = (subset(folder / ("mmlupro_" + v + ".parquet"), False) for v in ("73713573", "527feea0"))
    models = sorted(n[:-9] for n in meta if n.endswith("_law.pred"))
    runs = {m: [r for c in ("health", "law") for r in subset(folder / (m + "_" + c + ".pred"), True)] for m in models}
    if len(runs) != 10 or len(a) != 12032 or len(b) != 12032:
        raise ValueError("unexpected archive size")
    return {"old": a, "new": b, "runs": runs}
def project(data, meta):
    tables = {}
    for rows in [data["old"], data["new"], *data["runs"].values()]:
        for r in rows:
            texts, options = tables.setdefault(r["question_id"], ({}, {}))
            q = r["question"]
            raw = q.strip()
            label = str(texts.setdefault(raw, len(texts)))
            r["question"] = q[: len(q) - len(q.lstrip())] + label + q[len(q.rstrip()) :]
            r["options"] = [str(options.setdefault(x, len(options))) for x in r["options"]]
    data["sources"] = {n: v["sha256"] for n, v in meta.items()}
    return data
def main():
    ap = argparse.ArgumentParser(description="Verify public inputs and reproduce both missing-prediction policies.")
    ap.add_argument("--cache", type=Path, default=BASE / "cache")
    ap.add_argument("--fetch", action="store_true", help="Allow downloads for missing public files")
    ap.add_argument("--write-example", action="store_true", help="Rebuild the bundled equality-preserving example")
    args = ap.parse_args()
    meta = verify(args.cache, args.fetch)
    rows = load(args.cache, meta)
    expected = {p: audit(**rows, missing=p) for p in ["drop", "incorrect"]}
    data = project(rows, meta)
    for policy, original in expected.items():
        compressed = audit(data["old"], data["new"], data["runs"], missing=policy)
        if compressed != original:
            raise ValueError("projection changed the audit")
    if args.write_example:
        raw = json.dumps(data, ensure_ascii=True, separators=(",", ":"), sort_keys=True).encode()
        save(ROOT / "benchmark_key_audit/example.json.gz", gzip.compress(raw, compresslevel=9, mtime=0))
    for policy, original in expected.items():
        replay = demo(policy)
        if {k: replay[k] for k in original} != original or replay["sources"] != data["sources"]:
            raise ValueError("bundled example does not match the sources")
    print("Verified 22 SHA-256 digests, two releases, ten runs and both prediction policies.")
if __name__ == "__main__":
    main()
