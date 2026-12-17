from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from itertools import combinations
from string import ascii_uppercase
class AuditError(ValueError):
    """The comparison cannot be interpreted without an input correction."""
@dataclass(frozen=True, slots=True)
class Item:
    id: int | str
    question: str
    options: tuple[str, ...]
    key: str | None
    prediction: str | None
    problem: str | None
    @property
    def signature(self):
        return self.question, self.options
def id_order(value):
    return (isinstance(value, str), value)
def field(r, name, alias):
    if name in r and alias in r and (type(r[name]) is not type(r[alias]) or r[name] != r[alias]):
        raise AuditError(f"ambiguous fields {name} and {alias}")
    return r.get(name, r.get(alias))
def letter(v, n):
    return v if type(v) is str and len(v) == 1 and v in ascii_uppercase[:n] else None
def parse_row(r, run=False):
    if not isinstance(r, dict):
        raise AuditError("expected an object")
    uid = field(r, "question_id", "id")
    if type(uid) not in (str, int) or (isinstance(uid, str) and not uid.strip()):
        raise AuditError("expected a nonempty string or integer ID")
    q, opts = r.get("question"), field(r, "options", "choices")
    if not isinstance(q, str) or not q.strip():
        raise AuditError("missing question text")
    if (
        not isinstance(opts, (list, tuple))
        or not 2 <= len(opts) <= 26
        or any(not isinstance(x, str) or not x.strip() for x in opts)
    ):
        raise AuditError("expected 2 to 26 nonempty option strings")
    n = len(opts)
    raw, idx = r.get("answer"), r.get("answer_index")
    key, reason = letter(raw, n), None
    if raw is not None and key is None:
        reason = "invalid_answer"
    if idx is not None:
        if type(idx) is not int or not 0 <= idx < n:
            reason = "invalid_answer_index"
        elif raw is None:
            key = ascii_uppercase[idx]
        elif key != ascii_uppercase[idx]:
            reason = "inconsistent_key_fields"
    if reason is None and key is None and not run:
        reason = "missing_answer"
    pred = letter(field(r, "pred", "prediction"), n) if run else None
    return Item(uid, q, tuple(opts), key if reason is None else None, pred, reason)
def index(records: Iterable[dict], source: str, run=False):
    items = {}
    for pos, row in enumerate(records, 1):
        try:
            x = parse_row(row, run)
        except AuditError as e:
            raise AuditError(f"{source} row {pos} — {e}") from e
        if x.id in items:
            raise AuditError(f"{source} row {pos} — duplicate ID {x.id!r}")
        items[x.id] = x
    if not items:
        raise AuditError(f"{source} is empty")
    return items
def category(a, b):
    if a is None:
        return "added"
    if b is None:
        return "removed"
    if a.question != b.question:
        return "text_and_options_changed" if a.options != b.options else "text_changed"
    if a.options != b.options:
        return "reordered" if sorted(a.options) == sorted(b.options) else "options_changed"
    if a.key is None or b.key is None:
        return "unusable_key"
    return "stable" if a.key == b.key else "rekeyed"
def tally(values):
    return dict(sorted(Counter(values).items()))
def release_diff(left, right):
    kinds, changed, flags, usable = Counter(), [], [], set()
    observed = exact = moves = 0
    for uid in sorted(left.keys() | right.keys(), key=id_order):
        a, b = left.get(uid), right.get(uid)
        kind = category(a, b)
        kinds[kind] += 1
        for side, item in (("old", a), ("new", b)):
            if item and item.problem:
                flags.append({"id": uid, "side": side, "reason": item.problem})
            if item and len(set(item.options)) < len(item.options):
                flags.append({"id": uid, "side": side, "reason": "duplicate_option_text"})
        moved = False
        if a and b:
            exact += int(a.signature == b.signature)
            if a.key and b.key and a.key != b.key:
                observed += 1
                moved = (
                    a.question.strip() == b.question.strip()
                    and a.options != b.options
                    and sorted(a.options) == sorted(b.options)
                    and len(set(a.options)) == len(a.options)
                    and a.options[ord(a.key) - 65] == b.options[ord(b.key) - 65]
                )
                moves += int(moved)
        if kind in ("stable", "rekeyed"):
            usable.add(uid)
        if kind != "stable":
            changed.append(
                {
                    "id": uid,
                    "kind": kind,
                    "moved_same_answer": moved,
                    "old": a.key if a else None,
                    "new": b.key if b else None,
                }
            )
    common = len(left.keys() & right.keys())
    result = {
        "old_n": len(left),
        "new_n": len(right),
        "shared_ids": common,
        "exact_inputs": exact,
        "eligible": len(usable),
        "letter_changes": observed,
        "same_answer_moved": moves,
        "other_letter_changes": observed - moves - kinds["rekeyed"],
        "changed_inputs": common - exact,
        "key_changes": kinds["rekeyed"],
        "counts": dict(sorted(kinds.items())),
        "changes": changed,
        "warnings": flags,
    }
    return result, usable
def conflicts(runs, left, right):
    found, shared, compared = [], 0, 0
    if len(runs) < 2:
        return {"shared_inputs": 0, "multiple_keys_available": 0, "conflicts": []}
    groups = defaultdict(list)
    for name, run in runs.items():
        for uid, row in run.items():
            groups[uid, row.signature].append((name, row))
    for (uid, sig), members in groups.items():
        shared += int(len(members) == len(runs))
        keys = [item.key for _, item in members if item.key]
        if len(keys) < 2:
            continue
        compared += 1
        if len(set(keys)) < 2:
            continue
        def ref(src, uid=uid, sig=sig):
            r = src.get(uid)
            return r.key if r and r.signature == sig else None
        found.append(
            {
                "id": uid,
                "old": ref(left),
                "new": ref(right),
                "coverage": len(members),
                "keys": tally(keys),
                "predictions": tally(item.prediction or "missing" for _, item in members),
                "records": [{"run": name, "key": x.key, "prediction": x.prediction} for name, x in members],
            }
        )
    return {
        "shared_inputs": shared,
        "multiple_keys_available": compared,
        "conflicts": sorted(found, key=lambda x: id_order(x["id"])),
    }
def delta(before, after, n):
    return round(100 * (after - before) / n, 6) if n else None
def score_changes(name, ids, cache):
    before, after, gains, losses = (cache[name][k] for k in ("old", "new", "gains", "losses"))
    a, b = len(ids & before), len(ids & after)
    return {
        "name": name,
        "before": a,
        "after": b,
        "gains": len(ids & gains),
        "losses": len(ids & losses),
        "delta_pp": delta(a, b, len(ids)),
    }
def compare_models(runs, left, right, eligible, missing):
    cache, single = {}, []
    rekeys = {i for i in eligible if left[i].key != right[i].key}
    for name, run in runs.items():
        overlap = eligible.intersection(run)
        exact = {i for i in overlap if left[i].signature == run[i].signature}
        valid = {i for i in exact if run[i].prediction is not None}
        ids = valid if missing == "drop" else exact
        old = {i for i in ids if run[i].prediction == left[i].key}
        new = {i for i in ids if run[i].prediction == right[i].key}
        cache[name] = {"ids": ids, "old": old, "new": new, "gains": new - old, "losses": old - new}
        recorded = {i for i in ids if run[i].key}
        carried = {i for i in recorded if run[i].prediction == run[i].key}
        archive = {
            "n": len(recorded),
            "differences": sum(run[i].key != right[i].key for i in recorded),
            "as_stored": len(carried),
            "under_new": len(recorded & new),
        }
        counts = {
            "rows": len(run),
            "outside_eligible": len(run) - len(overlap),
            "mismatched_inputs": len(overlap) - len(exact),
            "missing_predictions": len(exact) - len(valid),
            "invalid_stored_keys": sum(bool(x.problem) for x in run.values()),
        }
        flips = [
            {"id": i, "old": left[i].key, "new": right[i].key, "prediction": run[i].prediction}
            for i in sorted((old ^ new), key=id_order)
        ]
        single.append(
            dict(
                n=len(ids),
                changed_keys=len(rekeys & ids),
                coverage=counts,
                archive=archive,
                flips=flips,
                **score_changes(name, ids, cache),
            )
        )
    def summary(names):
        ids = set.intersection(*(cache[n]["ids"] for n in names))
        return {
            "n": len(ids),
            "changed_keys": len(ids & rekeys),
            "scores": [score_changes(n, ids, cache) for n in names],
        }
    pairs = []
    for names in combinations(runs, 2):
        z = summary(names)
        a, b = z["scores"]
        x, y = (a[k] - b[k] for k in ("before", "after"))
        if not z["n"]:
            tag = "no_overlap"
        elif x * y < 0:
            tag = "reversal"
        elif not x and not y:
            tag = "tied"
        elif not x:
            tag = "tie_broken"
        elif not y:
            tag = "new_tie"
        else:
            tag = "same_order"
        pairs.append(dict(outcome=tag, **z))
    return {
        "singles": single,
        "common": summary(tuple(runs)) if runs else None,
        "pairs": pairs,
        "outcomes": tally(p["outcome"] for p in pairs),
    }
def audit(
    old: Iterable[dict], new: Iterable[dict], runs: Mapping[str, Iterable[dict]] | None = None, *, missing="drop"
):
    if missing not in ("drop", "incorrect"):
        raise AuditError("missing must be drop or incorrect")
    left, right = index(old, "old release"), index(new, "new release")
    if runs is not None and (not isinstance(runs, Mapping) or any(type(k) is not str or not k.strip() for k in runs)):
        raise AuditError("runs must map nonempty names to their records")
    scored = {name: index(runs[name], name, True) for name in sorted(runs or {})}
    diff, eligible = release_diff(left, right)
    return {
        "schema": 1,
        "missing": missing,
        "release": diff,
        "archive": conflicts(scored, left, right),
        "scoring": compare_models(scored, left, right, eligible, missing),
    }
