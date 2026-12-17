import argparse
import gzip
import json
import sys
from importlib.resources import files
from itertools import chain
from pathlib import Path
from .engine import AuditError, audit
from .formats import encode, fingerprint, records, save
def describe(z):
    d = z["release"]
    a = z["archive"]
    s = z["scoring"]
    lines = [
        f"{z['labels'][0]} → {z['labels'][1]}",
        f"{d['shared_ids']:,} shared IDs  |  {d['exact_inputs']:,} identical inputs  |  {d['eligible']:,} comparable keys",
        f"{d['letter_changes']:,} different letters  |  {d['key_changes']:,} rekeys on identical inputs  |  {d['same_answer_moved']:,} same answers moved  |  {d['other_letter_changes']:,} other edits",
        f"{d['changed_inputs']:,} modified inputs  |  {d['counts'].get('added', 0):,} added  |  {d['counts'].get('removed', 0):,} removed  |  {len(d['warnings']):,} data warnings",
    ]
    if not d["eligible"]:
        lines.append("No comparable answer keys. There is no estimate of score changes.")
    if s["singles"]:
        lines.append(
            f"{len(s['singles'])} runs  |  {len(a['conflicts'])} stored-key conflicts among {a['multiple_keys_available']:,} inputs with multiple keys"
        )
        for r in a["conflicts"][:5]:
            lines.append(f"  #{r['id']}  predictions {r['predictions']}  stored keys {r['keys']}")
        for k in s["singles"]:
            delta = f"{k['delta_pp']:+.3f} pp" if k["n"] else "no matched rows"
            lines.append(f"  {k['name']}   {k['before']} → {k['after']}   / {k['n']}   {delta}")
        if s["pairs"]:
            comparable = len(s["pairs"]) - s["outcomes"].get("no_overlap", 0)
            lines.append(
                f"{s['outcomes'].get('reversal', 0)} strict order reversals among {comparable} comparable pairs. Each pair uses its own common rows."
            )
    return "\n".join(lines)
def demo(policy):
    data = json.loads(gzip.decompress(files("benchmark_key_audit").joinpath("example.json.gz").read_bytes()))
    z = audit(data["old"], data["new"], data["runs"], missing=policy)
    z.update(labels=["Sep 2024", "Jan 2026"], example=True, sources=data["sources"])
    return z
def compare(a):
    runfiles = {}
    for spec in a.run:
        name, sep, filename = spec.partition("=")
        if not sep or not name.strip() or not filename.strip():
            raise AuditError("use --run NAME=PATH")
        p = Path(filename)
        parts = sorted(p.rglob("*_result.json")) if p.is_dir() else [p]
        if not parts:
            raise AuditError("no *_result.json in the run directory")
        runfiles.setdefault(name, []).extend(parts)
    paths = [a.old, a.new, *chain.from_iterable(runfiles.values())]
    if {p.resolve() for p in paths} & {p.resolve() for p in (a.json, a.html) if p}:
        raise AuditError("choose an output separate from all inputs")
    sources = {
        "old": fingerprint([a.old])[0],
        "new": fingerprint([a.new])[0],
        "runs": {name: fingerprint(parts) for name, parts in runfiles.items()},
    }
    z = audit(
        records(a.old),
        records(a.new),
        {n: chain.from_iterable(map(records, ps)) for n, ps in runfiles.items()},
        missing=a.missing,
    )
    z.update(labels=[a.old_label, a.new_label], example=False, sources=sources)
    return z
def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="benchmark-key-audit",
        description="Audit multiple-choice revisions, stored keys and fixed predictions locally.",
    )
    sub = parser.add_subparsers(dest="operation", required=True)
    sub.add_parser("demo", help="Replay a compact offline MMLU-Pro example")
    comp = sub.add_parser("compare", help="Compare two JSON, JSONL or Parquet releases")
    comp.add_argument("old", type=Path)
    comp.add_argument("new", type=Path)
    comp.add_argument(
        "--run",
        action="append",
        default=[],
        metavar="NAME=PATH",
        help="Repeat the same name for multiple files in one run",
    )
    comp.add_argument("--old-label", default="Before")
    comp.add_argument("--new-label", default="After")
    for cmd in sub.choices.values():
        cmd.add_argument("--json", type=Path, metavar="PATH", help="Write a machine-readable comparison")
        cmd.add_argument("--html", type=Path, metavar="PATH", help="Write a self-contained interactive report")
        cmd.add_argument(
            "--missing",
            choices=["drop", "incorrect"],
            default="drop",
            help="How to treat an absent or invalid prediction on a present row",
        )
        cmd.add_argument(
            "--fail-on",
            choices=["none", "rekey", "conflict", "change", "warning"],
            default="none",
            help="Exit 1 if this condition holds",
        )
    a = parser.parse_args(argv)
    try:
        if a.html and a.json and a.html.resolve() == a.json.resolve():
            raise AuditError("JSON and HTML need separate destinations")
        z = demo(a.missing) if a.operation == "demo" else compare(a)
        if a.html:
            from .render import render
            save(a.html, render(z).encode("utf8"))
        if a.json:
            save(a.json, encode(z))
        output = describe(z)
        print(output.encode(sys.stdout.encoding or "utf-8", "backslashreplace").decode(sys.stdout.encoding or "utf-8"))
        r = z["release"]
        return int(
            bool(
                {
                    "none": False,
                    "rekey": r["key_changes"],
                    "conflict": z["archive"]["conflicts"],
                    "change": r["changes"],
                    "warning": r["warnings"],
                }[a.fail_on]
            )
        )
    except (ValueError, OSError, OverflowError, TypeError) as e:
        print(f"Audit failed — {e}", file=sys.stderr)
        return 2
