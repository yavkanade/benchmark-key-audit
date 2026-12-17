import json
import unittest
from case_study.replay import ROOT, compare, sign, summarize
from itertools import combinations, product
class CaseStudyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = json.loads((ROOT / "evidence.json").read_bytes())
        cls.runs = data["runs"]
        cls.samples = data["samples"]
    def test_case_counts(self):
        expected = {
            "all": (4920, 98, 44, 68, 37),
            "untied": (3703, 67, 45, 39, 0),
            "distinct": (2397, 43, 41, 28, 26),
            "screened": (2064, 37, 42, 22, 19),
            "untruncated": (1954, 37, 44, 22, 10),
            "letters": (2064, 25, 44, 15, 7),
        }
        for label, target in expected.items():
            with self.subTest(label=label):
                sample = self.samples[label]
                result = summarize(sample, self.runs)
                self.assertEqual(
                    (
                        result["n"],
                        result["edits"],
                        result["settled"],
                        result["simple_screen"],
                        len(result["fixed_list"]),
                    ),
                    target,
                )
                for item, proof in result["witnesses"].items():
                    self.assertNotIn(item, proof["other_proposals"])
                    i, j = map(self.runs.index, proof["pair"].split("-"))
                    def gap(keys, sample=sample, i=i, j=j):
                        return (
                            sample["before"][i]
                            - sample["before"][j]
                            + sum(sample["changes"][k][i] - sample["changes"][k][j] for k in keys)
                        )
                    a = gap(proof["other_proposals"])
                    b = gap((*proof["other_proposals"], item))
                    self.assertEqual((a, b), (proof["original"], proof["proposed"]))
                    self.assertNotEqual(sign(a), sign(b))
    def test_two_complete_keys(self):
        sample = self.samples["all"]
        i, j = self.runs.index("R05"), self.runs.index("R09")
        for k, old, new in [(i, 3126, 3163), (j, 3145, 3182)]:
            self.assertEqual(sample["before"][k], old)
            self.assertEqual(old + sum(d[k] for d in sample["changes"].values()), new)
        p = compare(sample, i, j)
        self.assertEqual([p[k] for k in ("original", "proposed", "minimum", "maximum")], [-19, -19, -45, 7])
        effects = sorted(p["effects"].values(), reverse=True)
        self.assertEqual(effects, [2] * 7 + [1] * 12 + [-1] * 10 + [-2] * 8)
        self.assertEqual(sum(effects[:12]) - 19, 0)
        self.assertEqual(sum(effects[:13]) - 19, 1)
    def test_conditional_lists_and_tie_rules(self):
        for label, size, floor in (("screened", 9, 5), ("untruncated", 7, 3)):
            z = summarize(self.samples[label], self.runs)
            self.assertEqual(len(z["confirmed_if_upheld"]), size)
            self.assertEqual(min(v["minimum"] for k, v in z["pairs"].items() if k.startswith("R01-")), floor)
        pair = compare(self.samples["pair"], 4, 6)
        self.assertEqual(self.samples["pair"]["n"], 2311)
        self.assertEqual((pair["original"], pair["proposed"], pair["maximum"]), (-17, -15, -8))
    def test_small_cases_against_exhaustive_enumeration(self):
        edits = {"a": [1, -1, 0], "b": [-1, 0, 1], "c": [0, -1, -1], "d": [1, 1, 1]}
        for start in product(range(3, 6), repeat=3):
            sample = {"before": start, "n": 9, "changes": edits}
            summary = summarize(sample, ["A", "B", "C"])
            actual = {}
            for bits in product((0, 1), repeat=4):
                score = [v + sum(d[i] * x for d, x in zip(edits.values(), bits)) for i, v in enumerate(start)]
                actual[bits] = tuple(sign(a - b) for a, b in combinations(score, 2))
            needed = {
                k
                for i, k in enumerate(edits)
                if any(actual[bits] != actual[bits[:i] + (1 - bits[i],) + bits[i + 1 :]] for bits in actual)
            }
            self.assertEqual(needed, set(summary["fixed_list"]))
            cert = summary["confirmed_if_upheld"]
            if cert is not None:
                masks = [bits for bits in actual if all(v for k, v in zip(edits, bits) if k in cert)]
                self.assertEqual({actual[b] for b in masks}, {actual[(1, 1, 1, 1)]})
    def test_reject_misaligned_vectors(self):
        with self.assertRaises(ValueError):
            summarize({"n": 3, "before": [2, 1], "changes": {"a": [1]}}, ["A", "B"])
