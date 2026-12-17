import contextlib
import io
import json
import random
import tempfile
import unittest
from pathlib import Path
from benchmark_key_audit import AuditError, audit
from benchmark_key_audit.cli import demo, main
from benchmark_key_audit.formats import records
def question(i=0, k="A", **kw):
    return {"id": i, "question": "Which?", "options": ["red", "green", "blue"], "answer": k, **kw}
def run(i=0, p="A", k="A", **kw):
    return question(i, k, pred=p, **kw)
class AuditTests(unittest.TestCase):
    def test_pure_rekey(self):
        z = audit([question()], [question(k="C")], {"X": [run()], "Y": [run(p="C")]})
        pair = z["scoring"]["pairs"][0]
        self.assertEqual(pair["outcome"], "reversal")
        self.assertEqual(pair["scores"][0]["losses"], 1)
        self.assertEqual(pair["scores"][1]["gains"], 1)
        self.assertEqual(z["archive"]["conflicts"], [])
    def test_id_only_join_would_create_a_false_reversal(self):
        a = question()
        b = question(k="B", options=["green", "red", "blue"])
        z = audit([a], [b], {"old": [run()], "alt": [run(p="B")]})
        self.assertEqual(z["release"]["same_answer_moved"], 1)
        self.assertEqual(z["release"]["key_changes"], 0)
        self.assertEqual(z["scoring"]["pairs"][0]["outcome"], "no_overlap")
        self.assertIsNone(z["scoring"]["singles"][0]["delta_pp"])
    def test_whitespace_never_enters_scores(self):
        z = audit([question()], [question(k="B", question=" Which? ", options=["green", "blue", "red"])])
        self.assertEqual((z["release"]["other_letter_changes"], z["release"]["eligible"]), (1, 0))
    def test_separate_numeric_ids(self):
        z = audit([question(1)], [question("1")])
        self.assertEqual(z["release"]["counts"], {"added": 1, "removed": 1})
    def test_multiple_versions_same_id_in_archive(self):
        records = {"a": [run()], "b": [run(k="B", question="Which ?")], "c": [run(k="B")]}
        z = audit([question()], [question()], records)
        self.assertEqual(z["archive"]["shared_inputs"], 0)
        self.assertEqual(z["archive"]["conflicts"][0]["coverage"], 2)
        self.assertEqual(z["scoring"]["singles"][1]["coverage"]["mismatched_inputs"], 1)
    def test_strict_archive_matching(self):
        z = audit([question()], [question()], {"1": [run(k="A")], "2": [run(k="B", options=["red", "blue", "green"])]})
        self.assertEqual(z["archive"]["conflicts"], [])
        self.assertEqual(z["scoring"]["common"]["n"], 0)
    def test_duplicate_or_empty_inputs_never_overwrite(self):
        for bad in (
            [],
            [question(), question()],
            [question(id=False)],
            [question(id=1.5)],
            [question(options=["A", ""])],
            [question(question="  ")],
            [question(id="")],
            [question(question_id=1)],
        ):
            with self.subTest(bad=bad), self.assertRaises(AuditError):
                audit(bad, [question()])
        with self.assertRaises(AuditError):
            audit([question()], [question()], {"x": [run(), run()]})
    def test_inconsistent_indices_and_invalid_keys(self):
        for v in (
            question(answer_index=1),
            question(answer_index=True),
            question(k="D"),
            question(k="a"),
            question(k="AA"),
            question(k=None),
        ):
            with self.subTest(item=v):
                z = audit([v], [question()])
                self.assertEqual(z["release"]["counts"], {"unusable_key": 1})
                self.assertEqual(len(z["release"]["warnings"]), 1)
        z = audit([question(k=None, answer_index=1)], [question(k="B")])
        self.assertEqual(z["release"]["counts"], {"stable": 1})
    def test_repeated_option_warned_not_moved(self):
        z = audit([question(options=["red", "red", "blue"])], [question(k="B", options=["blue", "red", "red"])])
        self.assertEqual(z["release"]["same_answer_moved"], 0)
        self.assertEqual(len(z["release"]["warnings"]), 2)
    def test_exact_signatures_only_no_unicode_normalization(self):
        z = audit([question(question="é")], [question(question="e\u0301")])
        self.assertEqual(z["release"]["eligible"], 0)
    def test_absent_invalid_and_missing(self):
        base = [question(i) for i in range(4)]
        runs = {"a": [run(0), run(1, None), run(2, "Z")], "b": [run(0), run(1), run(2), run(3)]}
        for policy, total in [("drop", 1), ("incorrect", 3)]:
            z = audit(base, base, runs, missing=policy)
            self.assertEqual(z["scoring"]["pairs"][0]["n"], total)
            self.assertEqual(z["scoring"]["singles"][0]["coverage"]["missing_predictions"], 2)
        with self.assertRaises(AuditError):
            audit(base, base, missing="guess")
    def test_ties_are_distinct_from_reversals(self):
        a, b = [question()], [question(k="B")]
        for p, q, expected in [("C", "B", "tie_broken"), ("A", "C", "new_tie"), ("A", "A", "tied")]:
            z = audit(a, b, {"a": [run(p=p)], "b": [run(p=q)]})
            self.assertEqual(z["scoring"]["pairs"][0]["outcome"], expected)
    def test_row_order_and_swapping_versions(self):
        rng = random.Random(708)
        rows = [question(i, rng.choice("ABC")) for i in range(120)]
        other = [question(i, rng.choice("ABC")) for i in range(120)]
        logs = {n: [run(i, rng.choice("ABC")) for i in range(120) if rng.random() < 0.9] for n in ("a", "b", "c")}
        z = audit(rows, other, logs)
        rng.shuffle(rows)
        rng.shuffle(other)
        for v in logs.values():
            rng.shuffle(v)
        self.assertEqual(z, audit(rows, other, dict(reversed(list(logs.items())))))
        rev = audit(other, rows, logs)
        for p, q in zip(z["scoring"]["pairs"], rev["scoring"]["pairs"],strict=True):
            for f, g in zip(p["scores"], q["scores"],strict=True):
                self.assertEqual((f["before"], f["after"], f["gains"]), (g["after"], g["before"], g["losses"]))
                self.assertEqual(f["after"] - f["before"], f["gains"] - f["losses"])
    def test_aliases_optional_stored_key_and_invalid_run_metadata(self):
        row = {"question_id": "ab", "question": "X", "choices": ["one", "two"], "answer_index": 0}
        log = {"id": "ab", "question": "X", "options": ["one", "two"], "prediction": "B"}
        z = audit([row], [dict(row, answer_index=1)], {"x": [log], "y": [dict(log, answer="B", answer_index=0)]})
        self.assertEqual(z["scoring"]["common"]["scores"][0]["after"], 1)
        self.assertEqual(z["scoring"]["singles"][1]["coverage"]["invalid_stored_keys"], 1)
        self.assertEqual(z["archive"]["conflicts"], [])
    def test_json_html_and_safe_output(self):
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            old = t / "before.json"
            new = t / "after.jsonl"
            js = t / "report.json"
            html = t / "report.html"
            malicious = "</script><script>alert(1)</script>"
            old.write_text(json.dumps([question(malicious, question="private input")]))
            new.write_text(json.dumps(question(malicious, "B", question="private input")))
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                args = ["compare", str(old), str(new), "--json", str(js), "--html", str(html)]
                self.assertEqual(main([*args, "--fail-on", "rekey"]), 1)
                self.assertEqual(main([*args, "--fail-on", "conflict"]), 0)
                self.assertEqual(main([*args, "--json", str(old)]), 2)
                self.assertEqual(main([*args, "--json", str(html)]), 2)
            self.assertEqual(json.loads(js.read_bytes())["release"]["key_changes"], 1)
            self.assertNotIn("private input", js.read_text())
            self.assertNotIn(malicious, html.read_text(encoding="utf8"))
            self.assertNotIn(str(t), js.read_text())
    def test_duplicate_json_and_bad_jsonl(self):
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "test.jsonl"
            for bad in ['{"id":1,"id":2}', "{nope}"]:
                f.write_text(bad)
                with self.assertRaises(AuditError):
                    list(records(f))
    def test_demo_regression(self):
        for policy in ("drop", "incorrect"):
            z = demo(policy)
            r = z["release"]
            self.assertEqual(
                [
                    r[k]
                    for k in (
                        "shared_ids",
                        "eligible",
                        "letter_changes",
                        "key_changes",
                        "same_answer_moved",
                        "other_letter_changes",
                    )
                ],
                [12032, 11387, 173, 14, 151, 8],
            )
            a = z["archive"]
            self.assertEqual((a["shared_inputs"], a["multiple_keys_available"]), (1684, 1919))
            self.assertEqual(
                [(v["id"], v["keys"]) for v in a["conflicts"]], [(1289, {"A": 7, "C": 3}), (6392, {"B": 8, "D": 2})]
            )
            self.assertEqual(z["scoring"]["outcomes"], {"same_order": 45})
            if policy == "drop":
                p = next(
                    q
                    for q in z["scoring"]["pairs"]
                    if [x["name"] for x in q["scores"]] == ["GPT-4o-mini", "Mistral-Large-2407"]
                )
                self.assertEqual((p["n"], p["changed_keys"]), (1744, 13))
                self.assertEqual([(x["before"], x["after"]) for x in p["scores"]], [(862, 872), (1034, 1042)])
if __name__ == "__main__":
    unittest.main()
