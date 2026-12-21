"""CLI regressions, isolated from the checkout and the developer's Git settings."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class RegressionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(GIT_AUTHOR_DATE="2020-01-01T12:00:00Z", GIT_COMMITTER_DATE="2020-01-01T12:00:00Z",
                        GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                        GIT_CEILING_DIRECTORIES=str(self.root.parent), LC_ALL="C")

    def command(self, *args, stdin=None, **env):
        return subprocess.run(args, cwd=self.root, env={**self.env, **env}, input=stdin,
                              text=True, capture_output=True, timeout=20)

    def cli(self, name, *args, **kwargs):
        script, = (ROOT / "skills").glob(f"*/scripts/{name}.py")
        return self.command(sys.executable, script, *args, **kwargs)

    def git(self, *args):
        p = self.command("git", "-c", "user.name=Test", "-c", "user.email=t@example.invalid", *args)
        self.assertEqual(p.returncode, 0, p.stderr)
        return p.stdout.strip()

    def commit(self, state="good"):
        (self.root / "a.py").write_text(f"x = '{state}'\n")
        self.git("add", "a.py")
        self.git("commit", "-qm", state)

    def coverage(self, *args):
        (self.root / "lcov.info").write_text("SF:a.py\nDA:1,1\nend_of_record\n")
        return self.cli("coverage_gaps", "lcov.info", "--diff", "HEAD", "--json",
                        "--fail-under", "90", *args)

    def test_missing_diff_coverage(self):
        self.git("init", "-q")
        self.commit()
        (self.root / "b.py").write_text("y=1\n")
        self.git("add", "b.py")
        for options in [("--source", "."), ()]:
            with self.subTest(options=options):
                p = self.coverage(*options)
                self.assertEqual(p.returncode, 2, p.stderr)
                data = json.loads(p.stdout)
                self.assertEqual(data["unreported_files"], ["b.py"])
                self.assertIsNone(data["total"]["line_pct"])
        (self.root / "a.py").write_text("x=2\n")
        self.assertEqual(self.coverage().returncode, 2)
        self.assertEqual(self.coverage("--exclude", "b.py").returncode, 0)

    def test_docs_only_diff(self):
        self.git("init", "-q")
        self.commit()
        (self.root / "readme.md").write_text("docs\n")
        self.git("add", "readme.md")
        p = self.coverage()
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIsNone(json.loads(p.stdout)["total"]["line_pct"])

    def test_history_unavailable(self):
        for path in [self.env["PATH"], str(self.root)]:
            with self.subTest(path=path):
                p = self.cli("scan_secrets", ".", "--history", "--json", "--fail-on-findings", PATH=path)
                self.assertEqual(p.returncode, 2)
                self.assertTrue(p.stderr)
                self.assertEqual(json.loads(p.stdout)["history_status"], "incomplete")

    def test_python_type_checker(self):
        (self.root / "example.py").touch()
        for filename, config, detected in [
            ("ty.toml", "", True), ("pyproject.toml", "[tool.ty.rules]", True),
            ("pyproject.toml", "[tool.typo]", False),
        ]:
            with self.subTest(config=config):
                path = self.root / filename
                path.write_text(config)
                p = self.command(sys.executable, ROOT / "shared/scripts/detect_stack.py", ".", "--json")
                self.assertEqual(p.returncode, 0, p.stderr)
                data = json.loads(p.stdout)
                self.assertEqual("ty" in data["configured_tools"], detected)
                self.assertEqual(data["suggested_commands"]["python"]["types"], ["ty check"])
                path.unlink()

    def test_docker_final_stage(self):
        docker = self.root / "Dockerfile"
        for final, rule in [
            ("", "docker-user-inherited"), ("user 0:0", "docker-user-root"),
            ("USER app\nUSER root", "docker-user-root"), ("USER root\nUSER 1001", None),
        ]:
            with self.subTest(final=final):
                docker.write_text("FROM build AS builder\nUSER app\nFROM runtime\n" + final)
                p = self.cli("scan_secrets", ".", "--json")
                self.assertEqual(p.returncode, 0, p.stderr)
                rules = [item["rule"] for item in json.loads(p.stdout)["findings"]]
                self.assertEqual(rules, [rule] if rule else [])
                p = self.cli("scan_secrets", ".", "--json", "--no-config")
                self.assertEqual(json.loads(p.stdout)["findings"], [])

    def test_multiline_fallback_never_printed(self):
        import secrets
        value = secrets.token_hex(14)
        settings = self.root / "settings.py"
        settings.write_text('url = getenv(\n    "DATABASE_URL", "postgres://user:' + value + '@localhost/db"\n)\n')
        self.git("init", "-q")
        self.git("add", "settings.py")
        self.commit()
        for flags in [[], ["--json"]]:
            p = self.cli("scan_secrets", ".", "--history", *flags)
            self.assertEqual(p.returncode, 0)
            self.assertFalse(value in p.stdout or value in p.stderr)
            self.assertIn("url-credentials", p.stdout)
            if flags:
                data = json.loads(p.stdout)
                self.assertTrue(data["history"] and data["findings"])

    def test_clean_history(self):
        self.git("init", "-q")
        self.commit()
        p = self.cli("scan_secrets", ".", "--history", "--json", "--fail-on-findings")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout)["history"], [])

    def test_bisect_example(self):
        self.git("init", "-q")
        for state in ("good", "build-error", "bad"):
            self.commit(state)
        self.git("bisect", "start", "HEAD", "HEAD~2")
        guide = ROOT / "skills/root-cause-analysis/references/rca-techniques.md"
        example = next(line for line in guide.read_text().splitlines() if line.startswith("git bisect run "))
        command = example.replace("<build>", "! grep -q build-error a.py").replace(
            "<test command that exits 0 on good, 1 on bad>", "! grep -q bad a.py")
        p = self.command("sh", "-c", command)
        self.assertIn("git bisect skip", self.git("bisect", "log"), p.stdout + p.stderr)
        self.assertNotEqual(p.returncode, 0)

    def test_plain_diff(self):
        diff = "".join(f"--- a/{f}\n+++ b/{f}\n@@ -1 +1 @@\n-x\n+y\n" for f in ("one.py", "two.py"))
        p = self.cli("diff_risk", "-", "--json", stdin=diff)
        self.assertEqual(p.returncode, 0, p.stderr)
        files = json.loads(p.stdout)["files"]
        self.assertCountEqual([(f["path"], f["added"], f["removed"]) for f in files],
                              [("one.py", 1, 1), ("two.py", 1, 1)])

    def test_header_like_content_and_deletion(self):
        diff = "--- a/x.py\n+++ b/x.py\n@@ -1 +1 @@\n--- x\n+++ y\n--- a/y.py\n+++ /dev/null\n@@ -1 +0,0 @@\n-z\n"
        files = json.loads(self.cli("diff_risk", "-", "--json", stdin=diff).stdout)["files"]
        self.assertCountEqual([(f["path"], f["added"], f["removed"], f["status"]) for f in files],
                              [("x.py", 1, 1, "modified"), ("y.py", 0, 1, "deleted")])

    def test_churn_unavailable_vs_inactive(self):
        self.git("init", "-q")
        (self.root / "a.py").write_text("x=1\n")
        data = json.loads(self.cli("debt_hotspots", ".", "--json").stdout)
        self.assertFalse(data["summary"]["git_history"])
        self.assertEqual(data["cold_debt"], [])
        self.commit()
        data = json.loads(self.cli("debt_hotspots", ".", "--json", "--since", "2021-01-01").stdout)
        self.assertTrue(data["summary"]["git_history"])
        self.assertEqual(data["summary"]["files_changed_in_window"], 0)

    def test_shallow_history(self):
        self.git("init", "-q")
        self.commit()
        self.commit("second")
        self.git("clone", "--depth=1", self.root.as_uri(), "shallow")
        p = self.cli("debt_hotspots", "shallow", "--json", "--since", "2021-01-01")
        data = json.loads(p.stdout)
        self.assertEqual(data["summary"]["history_status"], "partial")
        self.assertEqual(data["cold_debt"], [])

        p = self.cli("scan_secrets", "shallow", "--history", "--json")
        self.assertEqual(p.returncode, 2, p.stderr)
        self.assertEqual(json.loads(p.stdout)["history_status"], "incomplete")

    def test_measured_diff_below_threshold(self):
        self.git("init", "-q")
        self.commit()
        (self.root / "a.py").write_text("x=2\n")
        (self.root / "lcov.info").write_text("SF:a.py\nDA:1,0\nend_of_record\n")
        p = self.cli("coverage_gaps", "lcov.info", "--diff", "HEAD", "--fail-under", "90", "--json")
        self.assertEqual(p.returncode, 1, p.stderr)
        self.assertEqual(json.loads(p.stdout)["total"]["line_pct"], 0)

    def test_benchmark_exit_codes(self):
        before = "10\n11\n10\n12\n11\n"
        (self.root / "a.txt").write_text(before)
        for sample, expected in [(before, 0), ("20\n21\n22\n20\n21\n", 1), ("", 2)]:
            with self.subTest(expected=expected):
                (self.root / "b.txt").write_text(sample)
                p = self.cli("bench_compare", "compare", "a.txt", "b.txt", "--fail-on-regression")
                self.assertEqual(p.returncode, expected, p.stderr)

    def test_benchmark_output_guard(self):
        runs = {}
        for name, text in [("before", "total 42"), ("same", "total 42"), ("changed", "total 41")]:
            p = self.cli("bench_compare", "run", "--name", name, "--runs", "3", "--warmup", "0",
                         "--out", f"{name}.json", "--", sys.executable, "-c", f"print({text!r})")
            self.assertEqual(p.returncode, 0, p.stderr)
            runs[name] = json.loads((self.root / f"{name}.json").read_text())
        self.assertTrue(runs["before"]["output_stable"])
        self.assertIsNotNone(runs["before"]["cpu_ms"])
        for after, expected in [("same", 0), ("changed", 1)]:
            with self.subTest(after=after):
                p = self.cli("bench_compare", "compare", "before.json", f"{after}.json",
                             "--require-same-output", "--json")
                self.assertEqual(p.returncode, expected, p.stderr)
                self.assertEqual(json.loads(p.stdout)["same_output"], after == "same")

    def test_benchmark_report_figures(self):
        (self.root / "a.txt").write_text("6150\n6151\n6152\n6149\n6153\n")
        (self.root / "b.txt").write_text("123\n124\n122\n123\n125\n")
        (self.root / "profile.txt").write_text("72003 calls, 99.1% in execute\n")
        table = self.cli("bench_compare", "table", "a.txt", "b.txt")
        self.assertEqual(table.returncode, 0, table.stderr)
        report = ("# Result\n" + table.stdout +
                  "Linux x86_64. Median 6.15 s -> 123 ms, 6,151 ms before, speedup x50.0, 99.1% of the time in execute.\n"
                  "Also 98% faster at p95, 95% CI shown above.\n"
                  "Invented: after 120 ms, speedup ×60.\n"
                  "P5 would save about ~40 ms (estimate).\n"
                  "## Estimated, not measured\n| P6 | 12 ms |\n")
        (self.root / "report.md").write_text(report)
        p = self.cli("bench_compare", "verify", "report.md", "a.txt", "b.txt",
                     "--evidence", "profile.txt", "--json")
        self.assertEqual(p.returncode, 1, p.stderr)
        untraced = {u["figure"] for u in json.loads(p.stdout)["untraced"]}
        self.assertEqual(untraced, {"120 ms", "×60"})
        p = self.cli("bench_compare", "verify", "report.md", "a.txt", "--json")
        self.assertIn("x50.0", {u["figure"] for u in json.loads(p.stdout)["untraced"]})
