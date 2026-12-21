import tempfile
from pathlib import Path
import unittest

from scripts import evaluate


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.rows = evaluate.catalog()
        self.answers = {k: r["expected"] for k, r in self.rows.items()}

    def test_blind_inputs_and_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "run"
            evaluate.prepare(self.rows, dest)
            self.assertFalse(list(dest.rglob("expected.md")))
            self.assertEqual(evaluate.changes(self.rows, dest), {})
            key = next(iter(self.rows))
            (dest / key / "unexpected.txt").write_text("extra")
            self.assertEqual(evaluate.changes(self.rows, dest), {key: ["unexpected.txt"]})

    def test_missing_answer_is_not_abstention(self):
        self.answers.pop(next(k for k, target in self.answers.items() if target is None))
        with self.assertRaises(ValueError):
            evaluate.score(self.rows, self.answers)

    def test_metrics_and_unreviewed_tasks(self):
        key = next(iter(self.rows))
        review = dict(expected=4, matched=2, valid_extra=1, false_positive=1,
                      rated=2, calibrated=1, passed=False)
        result = evaluate.score(self.rows, self.answers, {key: review})
        summary = result["results"]["all"]
        self.assertEqual(result["failed"], [key])
        self.assertEqual(summary["reviews"], 1)
        self.assertEqual(summary["recall"], 0.5)
        self.assertEqual(summary["precision"], 0.75)
        self.assertEqual(summary["calibration"], 0.5)
        self.assertIsNone(evaluate.score(self.rows, self.answers)["results"]["all"]["precision"])
        with self.assertRaises(ValueError):
            evaluate.review_counts(dict(review, matched=5))

    def test_incorrect_negative_route(self):
        key = next(k for k, target in self.answers.items() if target is None)
        self.answers[key] = self.rows[key]["group"]
        result = evaluate.score(self.rows, self.answers)
        self.assertEqual(result["failed"], [key])
        negatives = sum(r["kind"] == "negative" for r in self.rows.values())
        self.assertEqual(result["results"]["negative"]["routed"], negatives - 1)

    def test_every_skill_and_kind_is_covered(self):
        pairs = {(r["group"], r["kind"]) for r in self.rows.values()}
        self.assertEqual(pairs, {(s, k) for s in evaluate.SKILLS for k in evaluate.KINDS})
