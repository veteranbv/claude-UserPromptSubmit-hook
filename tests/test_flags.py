"""Drive both hooks through stdin, the way Claude Code does.

41f0840 listed -security in the help text and left it out of the flag map,
so the flag did nothing. The same commit skipped auto standards for -e and
-eng only, so -standards and -E injected the standards paragraph twice.
6b14db3 copied both mistakes into the Node port and added -r / -research
on that port only.
"""

import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY_HOOK = ROOT / "hooks" / "UserPromptSubmit" / "ultimate-prompt-hook.py"
JS_HOOK = ROOT / "nodejs" / "hooks" / "UserPromptSubmit" / "ultimate-prompt-hook.js"

STANDARDS = "Follow the project's principal engineering standards."
SECURITY = "Consider potential vulnerabilities"
RESEARCH = "identify the best solution"
STANDARDS_ALIASES = {"e", "eng", "standards"}
JS_ONLY_ALIASES = {"r", "research"}
ALIAS_LINE = re.compile(r"^- (-[a-z_]+(?:, -[a-z_]+)*)\s{2,}\S")
DATE_LINE = re.compile(r"\[Current Date: [^\]]+\]")


def advertised_aliases(help_text):
    found = set()
    for line in help_text.splitlines():
        match = ALIAS_LINE.match(line.strip())
        if match:
            found.update(re.findall(r"-([a-z_]+)", match.group(1)))
    return found


def normalize(text):
    return DATE_LINE.sub("[Current Date: DATE]", text).strip()


class FlagBehaviorTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name) / "home"
        self.home.mkdir()
        self.cwd = Path(self.tmp.name) / "project"
        self.cwd.mkdir()
        (self.cwd / "package.json").write_text("{}\n")
        self.addCleanup(self.tmp.cleanup)

    def run_hook(self, script, prompt=None, raw=None):
        command = ["python3" if script.suffix == ".py" else "node", str(script)]
        env = os.environ.copy()
        env["HOME"] = str(self.home)
        env["USER"] = "tester"
        env.pop("GIT_DIR", None)
        env.pop("GIT_WORK_TREE", None)
        if raw is None:
            raw = json.dumps({"prompt": prompt, "session_id": "t"}).encode()
        return subprocess.run(
            command,
            input=raw,
            capture_output=True,
            cwd=self.cwd,
            env=env,
        )

    def stdout(self, script, prompt):
        proc = self.run_hook(script, prompt)
        self.assertEqual(
            proc.returncode,
            0,
            proc.stderr.decode() or proc.stdout.decode(),
        )
        return proc.stdout.decode()

    def test_security_alias_injects_security_text(self):
        for script in (PY_HOOK, JS_HOOK):
            for prompt in (
                "review this payment code -security",
                "review this payment code -SECURITY",
                "review this payment code -sec",
                "review this payment code -s",
            ):
                out = self.stdout(script, prompt)
                self.assertIn(SECURITY, out, f"{script.name} {prompt}")
                self.assertEqual(out.count(STANDARDS), 1, f"{script.name} {prompt}")

    def test_standards_aliases_inject_the_paragraph_once(self):
        prompts = (
            "implement auth",
            "implement auth -e",
            "implement auth -eng",
            "implement auth -standards",
            "implement auth -E",
            "implement auth -STANDARDS",
        )
        for script in (PY_HOOK, JS_HOOK):
            for prompt in prompts:
                out = self.stdout(script, prompt)
                self.assertEqual(
                    out.count(STANDARDS),
                    1,
                    f"{script.name} {prompt}",
                )

    def test_help_does_not_say_a_bare_prompt_skips_standards(self):
        for script in (PY_HOOK, JS_HOOK):
            help_text = self.stdout(script, "-hh")
            self.assertNotIn("skips engineering standards", help_text, script.name)
            self.assertIn("security", advertised_aliases(help_text), script.name)

    def test_every_advertised_alias_does_something(self):
        for script in (PY_HOOK, JS_HOOK):
            aliases = advertised_aliases(self.stdout(script, "-hh"))
            self.assertIn("security", aliases, script.name)
            self.assertIn("standards", aliases, script.name)
            base = self.stdout(script, "implement the feature -not_a_real_flag_zz")
            self.assertEqual(base.count(STANDARDS), 1, script.name)
            for alias in sorted(aliases):
                out = self.stdout(script, f"implement the feature -{alias}")
                self.assertLessEqual(
                    out.count(STANDARDS),
                    1,
                    f"{script.name} -{alias} injected standards more than once",
                )
                if alias in STANDARDS_ALIASES:
                    self.assertEqual(out.count(STANDARDS), 1, f"{script.name} -{alias}")
                else:
                    self.assertNotEqual(
                        out,
                        base,
                        f"{script.name} -{alias} is advertised and ignored",
                    )

    def test_node_research_alias_is_the_only_catalog_difference(self):
        py_aliases = advertised_aliases(self.stdout(PY_HOOK, "-hh"))
        js_aliases = advertised_aliases(self.stdout(JS_HOOK, "-hh"))
        self.assertEqual(js_aliases - py_aliases, JS_ONLY_ALIASES)
        self.assertEqual(py_aliases - js_aliases, set())
        for prompt in ("implement the feature -r", "implement the feature -research"):
            out = self.stdout(JS_HOOK, prompt)
            self.assertIn(RESEARCH, out, prompt)

    def test_shared_prompts_match_across_runtimes(self):
        prompts = (
            "implement auth",
            "implement auth -security",
            "implement auth -standards",
            "implement auth -e",
            "list files",
            "hello",
            "review the api -u -s",
            "design a cache -u",
        )
        for prompt in prompts:
            py_out = normalize(self.stdout(PY_HOOK, prompt))
            js_out = normalize(self.stdout(JS_HOOK, prompt))
            self.assertEqual(py_out, js_out, prompt)

    def test_simple_prompts_skip_standards(self):
        for script in (PY_HOOK, JS_HOOK):
            for prompt in ("list files", "hello", "what is 2+2", "show me the files", "?"):
                out = self.stdout(script, prompt)
                self.assertNotIn(STANDARDS, out, f"{script.name} {prompt}")
                self.assertIn("Current Date:", out, f"{script.name} {prompt}")

    def test_node_accepts_leading_flags_and_bare_hh(self):
        out = self.stdout(JS_HOOK, "-u design a cache")
        self.assertIn("maximum amount of ultrathink", out)
        help_text = self.stdout(JS_HOOK, "hh")
        self.assertIn("available UserPromptSubmit hook flags", help_text)
        self.assertNotIn(STANDARDS, help_text)

    def test_invalid_json_exits_1(self):
        for script in (PY_HOOK, JS_HOOK):
            proc = self.run_hook(script, raw=b"not-json")
            self.assertEqual(
                proc.returncode,
                1,
                f"{script.name}: UserPromptSubmit exit 2 blocks the prompt. "
                "A broken hook must exit 1 so the prompt still reaches Claude.",
            )
            self.assertIn(b"Hook Error", proc.stderr)

    def test_log_failure_does_not_fail_the_hook(self):
        home_file = Path(self.tmp.name) / "home-file"
        home_file.write_text("not a directory")
        for script in (PY_HOOK, JS_HOOK):
            saved = self.home
            self.home = home_file
            try:
                out = self.stdout(script, "implement auth")
            finally:
                self.home = saved
            self.assertIn(STANDARDS, out, script.name)


if __name__ == "__main__":
    unittest.main()
