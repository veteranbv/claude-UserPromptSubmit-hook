"""Comments in the hook sources and the README shell blocks must stay gone.

41f0840 narrated the Python hook in comments, including a Pylance note
that named no rule. 6b14db3 copied that habit into the Node port.
The README shell blocks restated the command on the next line.
"""

import ast
import io
import tokenize
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY_HOOK = ROOT / "hooks" / "UserPromptSubmit" / "ultimate-prompt-hook.py"
JS_HOOK = ROOT / "nodejs" / "hooks" / "UserPromptSubmit" / "ultimate-prompt-hook.js"

FIX = (
    "Delete the comment. If it names a constraint, encode it as a test "
    "that fails when the constraint breaks."
)


def python_findings(source):
    findings = []
    try:
        tokens = tokenize.tokenize(io.BytesIO(source.encode()).readline)
    except tokenize.TokenizeError as exc:
        return [f"tokenize: {exc}"]
    for tok in tokens:
        if tok.type != tokenize.COMMENT:
            continue
        if tok.string.startswith("#!"):
            continue
        findings.append(f"line {tok.start[0]}: {tok.string}")
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return findings + [f"syntax: {exc}"]
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if ast.get_docstring(node, clean=False):
            findings.append(f"line {getattr(node, 'lineno', 1)}: docstring")
    return findings


class JSScan:
    def __init__(self, source):
        self.s = source
        self.n = len(source)
        self.i = 0
        self.line = 1
        self.findings = []

    def peek(self, offset=0):
        index = self.i + offset
        if index >= self.n:
            return ""
        return self.s[index]

    def bump(self):
        if self.peek() == "\n":
            self.line += 1
        self.i += 1

    def prev_code(self):
        index = self.i - 1
        while index >= 0 and self.s[index] in " \t\r\n":
            index -= 1
        if index < 0:
            return ""
        return self.s[index]

    def string(self, quote):
        self.bump()
        while self.i < self.n:
            char = self.peek()
            if char == "\\":
                self.bump()
                self.bump()
                continue
            self.bump()
            if char == quote:
                return

    def template(self):
        self.bump()
        while self.i < self.n:
            char = self.peek()
            if char == "\\":
                self.bump()
                self.bump()
                continue
            if char == "`":
                self.bump()
                return
            if char == "$" and self.peek(1) == "{":
                self.bump()
                self.bump()
                self.code(stop="}")
                if self.peek() == "}":
                    self.bump()
                continue
            self.bump()

    def regex(self):
        self.bump()
        in_class = False
        while self.i < self.n:
            char = self.peek()
            if char == "\\":
                self.bump()
                self.bump()
                continue
            if char == "\n":
                return
            if char == "[":
                in_class = True
            elif char == "]":
                in_class = False
            elif char == "/" and not in_class:
                self.bump()
                while self.peek() in "gimsuy":
                    self.bump()
                return
            self.bump()

    def line_comment(self):
        self.findings.append(f"line {self.line}: //")
        while self.i < self.n and self.peek() != "\n":
            self.bump()

    def block_comment(self):
        self.findings.append(f"line {self.line}: /*")
        self.bump()
        self.bump()
        while self.i < self.n and not (self.peek() == "*" and self.peek(1) == "/"):
            self.bump()
        if self.peek() == "*":
            self.bump()
            self.bump()

    def code(self, stop=None):
        while self.i < self.n:
            if stop is not None and self.peek() == stop:
                return
            char = self.peek()
            nxt = self.peek(1)
            if char in "'\"":
                self.string(char)
                continue
            if char == "`":
                self.template()
                continue
            if char == "/" and nxt == "/":
                self.line_comment()
                continue
            if char == "/" and nxt == "*":
                self.block_comment()
                continue
            if char == "/" and self.prev_code() in "([{=,:;!&|?+-*%^~<>":
                self.regex()
                continue
            self.bump()


def js_findings(source):
    scan = JSScan(source)
    scan.code()
    return scan.findings


def bash_fence_findings(source):
    findings = []
    in_bash = False
    for lineno, line in enumerate(source.splitlines(), 1):
        stripped = line.strip()
        if stripped.startswith("```"):
            if in_bash:
                in_bash = False
            else:
                in_bash = stripped == "```bash" or stripped.startswith("```bash ")
            continue
        if in_bash and stripped.startswith("#"):
            findings.append(f"line {lineno}: {stripped}")
    return findings


def render(findings):
    shown = findings[:12]
    extra = len(findings) - len(shown)
    lines = "\n".join(shown)
    if extra:
        lines += f"\n... {extra} more"
    return f"{FIX}\n{lines}"


class NoNarratingCommentsTest(unittest.TestCase):
    def test_python_hook_has_no_comments_or_docstrings(self):
        findings = python_findings(PY_HOOK.read_text())
        self.assertEqual(findings, [], render(findings))

    def test_node_hook_has_no_comments(self):
        findings = js_findings(JS_HOOK.read_text())
        self.assertEqual(findings, [], render(findings))

    def test_readme_shell_blocks_do_not_restate_commands(self):
        findings = []
        for path in sorted(ROOT.rglob("README.md")):
            for item in bash_fence_findings(path.read_text()):
                findings.append(f"{path.relative_to(ROOT)} {item}")
        self.assertEqual(findings, [], render(findings))


if __name__ == "__main__":
    unittest.main()
