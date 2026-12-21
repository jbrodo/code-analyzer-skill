"""Architectural Debt Index: metrics, history, findings and reference."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/architectural-debt-index/scripts/adi.py"
CASE = ROOT / "evals/cases/arch-debt"
FINDINGS = ["--findings", str(CASE / "findings/smell-and-security-check.md"),
            "--findings", str(CASE / "findings/test-gap-analysis.md"),
            "--findings", "performance-analysis=" + str(CASE / "findings/performance-analysis.json")]


class AdiTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", LC_ALL="C",
                        GIT_CEILING_DIRECTORIES=str(self.tmp))

    def run_adi(self, *args, cwd=None):
        return subprocess.run([sys.executable, SCRIPT, *map(str, args)], cwd=cwd or self.tmp, env=self.env,
                              text=True, capture_output=True, timeout=60)

    def adi(self, *args, cwd=None):
        p = self.run_adi(*args, "--json", cwd=cwd)
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def git(self, repo, *args):
        p = subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@example.invalid", *args],
                           cwd=repo, env=self.env, text=True, capture_output=True, timeout=20)
        self.assertEqual(p.returncode, 0, p.stderr)

    def test_eval_case_index_history_and_findings(self):
        d = self.adi(CASE, "--previous", CASE / "previous.json", *FINDINGS)
        self.assertEqual((d["index"]["adi"], d["index"]["W"], d["previous_adi"]), (1.4756, 8, 0.9444))
        self.assertIsNone(d["index"]["score"])
        got = [(s["id"], s["type"], s["subject"], s["trend"], s["history"]) for s in d["smells"]]
        self.assertEqual(got, [("AD1", "HL", "app/core", "stable", 1.0),
                               ("AD2", "CD", "app/billing", "increasing", 2.0),
                               ("AD3", "HL", "app/billing", "increasing", 2.0),
                               ("AD4", "UD", "app/billing", "new", 1.0)])
        self.assertAlmostEqual(sum(s["contribution"] for s in d["smells"]), d["index"]["adi"], places=3)
        cycle = d["smells"][1]
        self.assertEqual(cycle["vertices"], ["app/billing", "app/core", "app/storage"])
        self.assertEqual(cycle["confirmed_by"], ["AS1"])
        self.assertIn("SI1", cycle["findings"])
        hotspots = [m["module"] for m in d["module_table"] if m["hotspot"]]
        self.assertEqual(hotspots, ["app/billing", "app/storage"])
        modules = {f["id"]: f["module"] for f in d["findings"]}
        self.assertEqual(modules, {"SI1": "app/storage", "AS1": "app/billing", "CS1": "app/core",
                                   "TG1": "app/billing", "TG2": "app/notify", "P1": "app/reports"})
        self.assertEqual({f["skill"] for f in d["findings"]},
                         {"smell-and-security-check", "test-gap-analysis", "performance-analysis"})

    def test_findings_do_not_change_index_but_false_positive_does(self):
        base = self.adi(CASE)["index"]["adi"]
        self.assertEqual(self.adi(CASE, *FINDINGS)["index"]["adi"], base)
        fp = self.tmp / "fp.json"
        fp.write_text(json.dumps([{"id": "AS9", "file": "app/storage/repo.py", "status": "false-positive",
                                   "skill": "smell-and-security-check"}]))
        d = self.adi(CASE, "--findings", fp)
        cd = next(s for s in d["smells"] if s["type"] == "CD")
        self.assertFalse(cd["in_index"])
        self.assertLess(d["index"]["adi"], base)

    def test_pagerank_quantiles_and_single_version(self):
        d = self.adi(ROOT / "evals/cases/python-shop")
        self.assertEqual([s["type"] for s in d["smells"]], ["CD", "UD"])
        self.assertTrue(all(s["trend"] == "single-version" and s["history"] == 1 for s in d["smells"]))
        pr = d["raw"]["pagerank"]
        self.assertAlmostEqual(sum(pr) / len(pr), 1.0, places=3)
        self.assertTrue(all(0 <= s["severity_q"] <= 1 and 0 <= s["pagerank_q"] <= 1 for s in d["smells"]))

    def test_previous_revision_icpd_and_fail_on_increase(self):
        repo = self.tmp / "repo"
        shutil.copytree(CASE / "app", repo / "app")
        cur = (repo / "app/storage/repo.py").read_text()
        (repo / "app/storage/repo.py").write_text(
            cur.replace("\nfrom app.billing.models import INVOICE_STATES\n", "").replace("INVOICE_STATES[row[3]]", "row[3]"))
        self.git(repo, "init", "-q")
        self.git(repo, "add", "-A")
        self.git(repo, "commit", "-qm", "v1")
        (repo / "app/storage/repo.py").write_text(cur)
        for i in range(3):
            for f in ("app/admin/panel.py", "app/reports/monthly.py"):
                with open(repo / f, "a") as fh:
                    fh.write(f"# {i}\n")
            self.git(repo, "commit", "-qam", f"c{i}")
        before = sorted(p.relative_to(repo) for p in repo.rglob("*") if ".git" not in p.parts)
        d = self.adi(".", "--previous-rev", "HEAD~3", "--icpd", cwd=repo)
        self.assertEqual(d["previous_adi"], 0.9444)
        icpd = [s for s in d["smells"] if s["type"] == "ICPD"]
        self.assertEqual([s["vertices"] for s in icpd], [["app/admin/panel.py", "app/reports/monthly.py"]])
        self.assertFalse(icpd[0]["in_index"])
        self.assertEqual(next(s for s in d["smells"] if s["type"] == "CD")["trend"], "increasing")
        with_icpd = self.adi(".", "--icpd-in-index", cwd=repo)
        self.assertTrue(any(s["type"] == "ICPD" and s["in_index"] for s in with_icpd["smells"]))
        self.assertGreater(with_icpd["index"]["W"], d["index"]["W"])
        p = self.run_adi(".", "--previous-rev", "HEAD~3", "--fail-on-increase", cwd=repo)
        self.assertEqual(p.returncode, 1, p.stderr)
        self.assertEqual(self.run_adi(".", "--fail-above", "5", cwd=repo).returncode, 0)
        after = sorted(p.relative_to(repo) for p in repo.rglob("*") if ".git" not in p.parts)
        self.assertEqual(before, after)

    def test_gate_requires_a_valid_baseline(self):
        for args in [("--fail-on-increase",), ("--fail-above", "nan"),
                     ("--min-confidence", "inf"), ("--ud-ratio", "-1")]:
            self.assertEqual(self.run_adi(CASE, *args).returncode, 2)
        report = self.tmp / "invalid.json"
        for value in (None, True, -1, float("nan"), "1"):
            report.write_text(json.dumps({"smells": [], "index": {"adi": value}}))
            p = self.run_adi(CASE, "--previous", report, "--fail-on-increase")
            self.assertEqual(p.returncode, 2, p.stderr)

    def test_invalid_reference_cannot_generate_a_score(self):
        ref = self.tmp / "ref.json"
        for value in ({}, {"projects": 4, "adi": [1] * 5}, {"pagerank": [True]},
                      {"severity": {"HL": [-1]}}, {"adi": [float("inf")]}):
            ref.write_text(json.dumps(value))
            p = self.run_adi(CASE, "--reference", ref)
            self.assertEqual(p.returncode, 2, p.stderr)
            self.assertNotIn("Traceback", p.stderr)

    def test_reference_gives_score(self):
        runs = []
        for i, case in enumerate(["arch-debt", "python-shop", "arch-debt", "python-shop", "arch-debt"]):
            out = self.tmp / f"run{i}.json"
            out.write_text(json.dumps(self.adi(ROOT / "evals/cases" / case)))
            runs.append(out)
        ref = self.tmp / "ref.json"
        p = self.run_adi("--build-reference", ref, *runs)
        self.assertEqual(p.returncode, 0, p.stderr)
        data = json.loads(ref.read_text())
        self.assertEqual(len(data["adi"]), 5)
        d = self.adi(CASE, "--reference", ref)
        self.assertEqual(d["index"]["quantile_reference"], "external")
        self.assertIn(d["index"]["score"], range(1, 6))

    def test_markdown_report_and_bad_input(self):
        p = self.run_adi(CASE, *FINDINGS)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("**ADI = ", p.stdout)
        self.assertIn("| app/billing |", p.stdout)
        self.assertEqual(self.run_adi(self.tmp / "missing").returncode, 2)
        self.assertEqual(self.run_adi(CASE, "--findings", self.tmp / "none.md").returncode, 2)


if __name__ == "__main__":
    unittest.main()
