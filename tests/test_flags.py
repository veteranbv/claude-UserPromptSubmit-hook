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
import stat
import subprocess
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY_HOOK = ROOT / "hooks" / "UserPromptSubmit" / "ultimate-prompt-hook.py"
JS_HOOK = ROOT / "nodejs" / "hooks" / "UserPromptSubmit" / "ultimate-prompt-hook.js"

STANDARDS = "Follow the project's principal engineering standards."
SECURITY = "Consider potential vulnerabilities"
ULTRATHINK = "maximum amount of ultrathink"
RESEARCH = "identify the best solution"
# One phrase from the text each flag adds. -ctx and -hh have tests of their own.
PHRASES = {
    "u": ULTRATHINK,
    "th": "Think hard about this problem",
    "t": "Think step by step",
    "e": STANDARDS,
    "clean": "Apply clean code principles",
    "p": "Create a detailed plan",
    "v": "Be verbose",
    "s": SECURITY,
    "test": "Include comprehensive unit tests",
    "doc": "Provide detailed documentation",
    "perf": "Optimize for performance",
    "review": "Review this code critically",
    "refactor": "Refactor for clarity",
    "debug": "Debug systematically",
    "api": "Follow REST/GraphQL best practices",
    "ng": "Do not guess or make assumptions",
}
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

    def run_hook(self, script, prompt=None, raw=None, delay=0, **extra_env):
        command = ["python3" if script.suffix == ".py" else "node", str(script)]
        env = os.environ.copy()
        env["HOME"] = str(self.home)
        env["USER"] = "tester"
        env.pop("GIT_DIR", None)
        env.pop("GIT_WORK_TREE", None)
        env.update(extra_env)
        if raw is None:
            raw = json.dumps({"prompt": prompt, "session_id": "t"}).encode()
        with subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=self.cwd,
            env=env,
        ) as proc:
            time.sleep(delay)
            try:
                out, err = proc.communicate(raw, timeout=20)
            except subprocess.TimeoutExpired:
                proc.kill()
                raise
        return subprocess.CompletedProcess(command, proc.returncode, out, err)

    def stdout(self, script, prompt=None, **options):
        proc = self.run_hook(script, prompt, **options)
        self.assertEqual(
            proc.returncode,
            0,
            proc.stderr.decode() or proc.stdout.decode(),
        )
        return proc.stdout.decode()

    def both(self, prompts):
        """Yield (script, prompt, output) for both hooks. Runs a few at a time."""
        jobs = [(script, prompt) for prompt in prompts for script in (PY_HOOK, JS_HOOK)]
        with ThreadPoolExecutor() as pool:
            for job, out in zip(jobs, pool.map(lambda job: self.stdout(*job), jobs)):
                yield *job, out

    def logged(self):
        log = self.home / ".claude" / "logs" / "prompt_hooks.jsonl"
        return json.loads(log.read_text().splitlines()[-1])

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
            self.assertNotIn(STANDARDS, help_text, script.name)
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

    def test_every_flag_adds_its_own_text_in_both_versions(self):
        for script, prompt, out in self.both(f"hello -{alias}" for alias in PHRASES):
            found = [alias for alias, phrase in PHRASES.items() if phrase in out]
            self.assertEqual(found, [prompt.split("-")[1]], f"{script.name} {prompt}")
        aliases = advertised_aliases(self.stdout(PY_HOOK, "-hh")) - {"hh", "hhelp"}
        texts = {}
        for _, prompt, out in self.both(f"hello -{alias}" for alias in sorted(aliases)):
            self.assertEqual(texts.setdefault(prompt, normalize(out)), normalize(out), prompt)

    def test_node_research_alias_is_the_only_catalog_difference(self):
        py_help, js_help = (normalize(self.stdout(script, "-hh")) for script in (PY_HOOK, JS_HOOK))
        self.assertEqual([line for line in js_help.splitlines() if "-research" not in line], py_help.splitlines())
        py_aliases = advertised_aliases(py_help)
        js_aliases = advertised_aliases(js_help)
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
            "design a cache -p -u -p",
            "  design   a cache  -u \n",
            "-u -p",
            "",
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

    def test_only_a_prompt_that_asks_for_no_work_goes_without_standards(self):
        work = (
            "find and fix the memory leak in the worker",
            "get rid of the global state in the parser",
            "show a loading spinner",
            "when I click save the app crashes",
            "which-key plugin needs git bindings",
            "what the export needs is a progress bar",
            "list view: sort by name",
            "list files, then tidy them",
            "list files and delete old ones",
            "thanks! now tidy the export",
            "hey, the login page is broken",
            "I want a dark mode, ok?",
            "is it possible to add a dark mode?",
            "why is this slow? tidy it, ok?",
            "can you tidy the parser?",
            "why don't we cache this?",
            "how about a dark mode?",
            "what if we cache this?",
        )
        quick = (
            "why is the sky blue?",
            "is this function thread safe?",
            "why does the scheduler start two jobs at the same time?",
            "what is the prefix of the address?",
            "what's the difference between these two, and which one is faster?",
            "can you explain this error?",
            "show me the README",
            "show me the last 10 commits",
            "which files use the old name",
            "what's 2+2",
            "Explain this function.",
            "ls ..",
            "Good morning!",
            "ok thanks",
            "thank you so much",
            "bye",
        )
        for script, prompt, out in self.both(work + quick):
            self.assertEqual(STANDARDS in out, prompt in work, f"{script.name} {prompt}")

    def test_two_names_for_one_flag_apply_it_once(self):
        for script in (PY_HOOK, JS_HOOK):
            for prompt, text in (
                ("implement auth -e -standards", STANDARDS),
                ("implement auth -s -u -security", SECURITY),
                ("implement auth -u -ultrathink -U", ULTRATHINK),
            ):
                out = self.stdout(script, prompt)
                self.assertEqual(out.count(text), 1, f"{script.name} {prompt}")
        out = self.stdout(JS_HOOK, "-u design a cache -ultrathink")
        self.assertEqual(out.count(ULTRATHINK), 1)

    def test_words_that_start_like_a_greeting_are_work(self):
        for script in (PY_HOOK, JS_HOOK):
            for prompt in ("hide the sidebar", "highlight failing tests", "history page paging"):
                out = self.stdout(script, prompt)
                self.assertIn(STANDARDS, out, f"{script.name} {prompt}")
            for prompt in ("hi", "Hi!", "thanks, that works", "thank you", "  hello", "\nlist files"):
                out = self.stdout(script, prompt)
                self.assertNotIn(STANDARDS, out, f"{script.name} {prompt!r}")

    def test_space_around_the_prompt_keeps_its_flags(self):
        for script in (PY_HOOK, JS_HOOK):
            for prompt in ("design a cache -u ", "design a cache -u\n\n", "design a cache\t-u\t", " -u "):
                out = self.stdout(script, prompt)
                self.assertIn(ULTRATHINK, out, f"{script.name} {prompt!r}")

    def test_dashes_inside_the_prompt_are_not_flags(self):
        for script in (PY_HOOK, JS_HOOK):
            for prompt in ("run ls -u on the folder", "sort -u.", "try x-u", "count to -5", "use --u"):
                out = self.stdout(script, prompt)
                self.assertNotIn(ULTRATHINK, out, f"{script.name} {prompt!r}")
                self.assertEqual(self.logged()["flags"], [], f"{script.name} {prompt!r}")
                self.assertEqual(self.logged()["clean_prompt"], prompt, script.name)

    def test_long_runs_of_spaces_or_dashes_are_quick(self):
        for script in (PY_HOOK, JS_HOOK):
            for middle in (" " * 200_000, "-a " * 60_000):
                out = self.stdout(script, f"fix{middle}this -u")
                self.assertIn(ULTRATHINK, out, script.name)
            for prompt in ("why" + "?" * 200_000 + "x", "hi" + "," * 200_000 + "x", "ls " + "a" * 200_000 + " b" * 9):
                self.assertIn(STANDARDS, self.stdout(script, prompt), script.name)

    def test_node_accepts_leading_flags_and_bare_hh(self):
        out = self.stdout(JS_HOOK, "-u design a cache")
        self.assertIn("maximum amount of ultrathink", out)
        help_text = self.stdout(JS_HOOK, "-hh")
        expected = self.logged()
        self.assertIn("available UserPromptSubmit hook flags", help_text)
        self.assertNotIn(STANDARDS, help_text)
        for prompt in ("hh", "HH", " hh\n"):
            self.assertEqual(self.stdout(JS_HOOK, prompt), help_text, repr(prompt))
            log = self.logged()
            self.assertEqual(log, {**expected, "original_prompt": prompt, "timestamp": log["timestamp"]}, repr(prompt))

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

    def test_long_prompt_keeps_its_flags(self):
        for script in (PY_HOOK, JS_HOOK):
            for size in (32_000, 200_000):
                out = self.stdout(script, f"fix this log {'y' * size} -u")
                self.assertIn(ULTRATHINK, out, f"{script.name} {size}")

    def test_prompt_that_arrives_late_keeps_its_flags(self):
        for script in (PY_HOOK, JS_HOOK):
            out = self.stdout(script, "design a cache -u", delay=1)
            self.assertIn(ULTRATHINK, out, script.name)

    def test_unknown_flag_named_like_an_object_member_is_ignored(self):
        for script in (PY_HOOK, JS_HOOK):
            base = self.stdout(script, "explain the class -not_a_real_flag_zz")
            for alias in ("constructor", "__proto__"):
                out = self.stdout(script, f"explain the class -{alias}")
                self.assertEqual(out, base, f"{script.name} -{alias}")

    def test_branch_name_that_is_not_utf8(self):
        subprocess.run(["git", "init", "-q", str(self.cwd)], check=True)
        (self.cwd / ".git" / "HEAD").write_bytes(b"ref: refs/heads/caf\xe9\n")
        for script in (PY_HOOK, JS_HOOK):
            out = self.stdout(script, "design a cache -u")
            self.assertIn("[Git Branch: caf\ufffd]", out, script.name)
            self.assertIn(ULTRATHINK, out, script.name)

    def test_utf8_in_and_out_whatever_the_locale(self):
        raw = '{"prompt": "caf\u00e9 -hh", "session_id": "t"}'.encode()
        for script in (PY_HOOK, JS_HOOK):
            out = self.stdout(script, raw=raw, PYTHONIOENCODING="ascii")
            self.assertIn("\U0001f9e0 THINKING MODES", out, script.name)
        log = self.home / ".claude" / "logs" / "prompt_hooks.jsonl"
        for line in log.read_text().splitlines():
            self.assertEqual(json.loads(line)["clean_prompt"], "caf\u00e9")

    def test_date_is_today(self):
        for script in (PY_HOOK, JS_HOOK):
            days = {date.today()}
            out = self.stdout(script, "hello")
            days.add(date.today())
            self.assertIn(out.strip(), {f"[Current Date: {day:%B} {day.day}, {day.year}]" for day in days}, script.name)

    def test_log_says_what_the_hook_did(self):
        for script in (PY_HOOK, JS_HOOK):
            for prompt, expected in (
                ("design a cache -u -nope -S", {
                    "session_id": "t", "clean_prompt": "design a cache", "flags": ["u", "nope", "s"],
                    "applied_flags": ["u", "s"], "auto_applied_standards": True, "help_request": None,
                }),
                ("-hh", {
                    "session_id": "t", "clean_prompt": "", "flags": ["hh"],
                    "applied_flags": ["hh"], "auto_applied_standards": None, "help_request": True,
                }),
                ("tidy the cache -hh", {
                    "session_id": "t", "clean_prompt": "tidy the cache", "flags": ["hh"],
                    "applied_flags": ["hh"], "auto_applied_standards": None, "help_request": None,
                }),
            ):
                out = self.stdout(script, prompt)
                log = self.logged()
                self.assertEqual({key: log.get(key) for key in expected}, expected, f"{script.name} {prompt}")
                self.assertEqual(log["original_prompt"], prompt, script.name)
                self.assertEqual(log["injected_context"].strip(), out.strip(), f"{script.name} {prompt}")

    def test_only_the_owner_can_read_the_log(self):
        log = self.home / ".claude" / "logs" / "prompt_hooks.jsonl"
        for script in (PY_HOOK, JS_HOOK):
            self.stdout(script, "a new log")
            self.assertEqual(stat.S_IMODE(log.stat().st_mode), 0o600, script.name)
            log.chmod(0o644)
            self.stdout(script, "a log from an older version")
            self.assertEqual(stat.S_IMODE(log.stat().st_mode), 0o600, script.name)
            self.assertEqual(len(log.read_text().splitlines()), 2, script.name)
            log.unlink()

    def test_sessions_that_log_at_the_same_time_keep_their_lines_apart(self):
        # The hook's own function, many times over: whole hook runs rarely write at the same moment.
        writer = (
            "import runpy, sys; hook = runpy.run_path(sys.argv[1]); entry = hook['PromptEnhancer']()\n"
            "entry.log_event('original_prompt', sys.argv[2] * 200_000)\n"
            "for _ in range(40): hook['write_log'](entry)"
        )
        env = {**os.environ, "HOME": str(self.home)}
        writers = [subprocess.Popen(["python3", "-c", writer, str(PY_HOOK), letter], env=env) for letter in "abcd"]
        self.assertEqual([proc.wait(60) for proc in writers], [0] * 4)
        log = self.home / ".claude" / "logs" / "prompt_hooks.jsonl"
        found = [json.loads(line)["original_prompt"] for line in log.read_text().splitlines()]
        self.assertEqual({letter: found.count(letter * 200_000) for letter in "abcd"}, dict.fromkeys("abcd", 40))

    def test_project_context_names_the_tool(self):
        for files, expected in (
            (["bun.lock"], "Node.js (Bun)"),
            (["bun.lockb"], "Node.js (Bun)"),
            (["package-lock.json"], "Node.js (npm)"),
            (["yarn.lock"], "Node.js (Yarn)"),
            (["pnpm-lock.yaml"], "Node.js (pnpm)"),
            (["requirements.txt"], "Python, Node.js (npm)"),
            (["pyproject.toml", "poetry.lock"], "Python (Poetry), Node.js (npm)"),
            (["pyproject.toml", "uv.lock"], "Python (uv), Node.js (npm)"),
            (["build.gradle.kts"], "Node.js (npm), Java (Gradle)"),
            (["build.gradle", "build.gradle.kts"], "Node.js (npm), Java (Gradle)"),
        ):
            for name in files:
                (self.cwd / name).touch()
            for script in (PY_HOOK, JS_HOOK):
                out = self.stdout(script, "explain the build -ctx")
                self.assertIn(f"[Project Context: {expected}]", out, f"{script.name} {files}")
            for name in files:
                (self.cwd / name).unlink()

    def test_readme_commands_do_not_start_with_a_dash(self):
        readme = (ROOT / "README.md").read_text()
        self.assertNotRegex(readme, r'claude -p "-')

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
