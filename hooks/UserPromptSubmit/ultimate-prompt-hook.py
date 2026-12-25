#!/usr/bin/env python3

import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Tuple

ENABLE_LOGGING = True
LOG_DIR = Path.home() / ".claude" / "logs"

GROUP_TITLES = {
    "thinking": "🧠 THINKING MODES",
    "quality": "🏗️ QUALITY & STANDARDS",
    "development": "💻 DEVELOPMENT MODES",
    "other": "🔧 OTHER OPTIONS",
}


def format_date(when: datetime) -> str:
    return when.strftime("%B {}, %Y").format(when.day)


class PromptEnhancer:
    def __init__(self) -> None:
        now = datetime.now()
        self.contexts: List[str] = []
        self.log_data: Dict[str, Any] = {
            "timestamp": now.isoformat(),
            "formatted_date": format_date(now),
        }

    def add_context(self, context: str) -> None:
        if context and context.strip():
            self.contexts.append(context.strip())

    def log_event(self, key: str, value: Any) -> None:
        self.log_data[key] = value


def ultrathink() -> str:
    return "\n\nUse the maximum amount of ultrathink. Take all the time you need. It's much better if you do too much research and thinking than not enough."


def engineering_standards() -> str:
    return """

Follow the project's principal engineering standards. No shortcuts, stubs, or hardcoded values. We build it right the first time: clean, robust, and production ready. No halfway measures.

Keep it tight. Use the simplest solution that meets the need with high quality. Do not overengineer. Do not create new files, layers, or abstractions unless they are clearly necessary. Every line of code should earn its place. Simplicity is earned through understanding, not guesswork.

Make it clean. Make it count.

If you encounter uncertainty, lack context, or are not confident in the solution, stop. Do not guess or make things up. It is not only okay, it is expected, to ask for clarification or help. Excellence includes knowing when to pause."""


def think_hard() -> str:
    return "\n\nThink hard about this problem. Consider multiple approaches and evaluate trade-offs before implementing."


def think() -> str:
    return "\n\nThink step by step through this problem before implementing."


def plan() -> str:
    return "\n\nCreate a detailed plan before starting implementation. Break down the task into clear steps and identify potential challenges."


def verbose() -> str:
    return "\n\nBe verbose in your explanations. Include detailed comments explaining the why behind decisions, not just the what."


def security() -> str:
    return "\n\nFocus on security best practices. Consider potential vulnerabilities, input validation, authentication, and data protection."


def test() -> str:
    return "\n\nInclude comprehensive unit tests for all functionality. Follow TDD principles where appropriate. Tests should be clear, focused, and cover edge cases."


def doc() -> str:
    return "\n\nProvide detailed documentation with examples. Include docstrings, type hints, and usage examples. Documentation should be clear to someone unfamiliar with the codebase."


def perf() -> str:
    return "\n\nOptimize for performance. Consider algorithmic complexity, memory usage, and potential bottlenecks. Include benchmarks where relevant."


def review() -> str:
    return "\n\nReview this code critically. Look for bugs, code smells, performance issues, security vulnerabilities, and suggest improvements. Be thorough but constructive."


def refactor() -> str:
    return "\n\nRefactor for clarity and maintainability. Improve naming, reduce complexity, eliminate duplication, and enhance readability without changing functionality."


def debug() -> str:
    return "\n\nDebug systematically. Add logging, check assumptions, trace execution flow, and identify the root cause before proposing fixes."


def api() -> str:
    return "\n\nFollow REST/GraphQL best practices. Design clear, consistent, and well-documented APIs. Consider versioning, error handling, and client developer experience."


def clean() -> str:
    return "\n\nApply clean code principles: meaningful names, small functions, single responsibility, DRY, and SOLID principles. Code should be self-documenting."


def no_guess() -> str:
    return "\n\nDo not guess or make assumptions. If something is unclear or you lack necessary context, stop and ask for clarification. It's better to ask than to implement incorrectly."


def project_context() -> str:
    contexts: List[str] = []
    python_files = [
        "pyproject.toml",
        "setup.py",
        "requirements.txt",
        "environment.yml",
    ]
    python_tools = {
        "uv.lock": "uv",
        "poetry.lock": "Poetry",
        "Pipfile.lock": "Pipenv",
        ".venv": "venv",
        "conda-meta": "Conda",
    }

    if any(Path(path).exists() for path in python_files):
        tools = [name for path, name in python_tools.items() if Path(path).exists()]
        if tools:
            contexts.append(f"Python ({', '.join(tools)})")
        else:
            contexts.append("Python")

    if Path("package.json").exists():
        if Path("yarn.lock").exists():
            contexts.append("Node.js (Yarn)")
        elif Path("pnpm-lock.yaml").exists():
            contexts.append("Node.js (pnpm)")
        elif Path("bun.lock").exists() or Path("bun.lockb").exists():
            contexts.append("Node.js (Bun)")
        else:
            contexts.append("Node.js (npm)")

    ecosystems = {
        "Cargo.toml": "Rust",
        "go.mod": "Go",
        "pom.xml": "Java (Maven)",
        "build.gradle": "Java (Gradle)",
        "build.gradle.kts": "Java (Gradle)",
        "Gemfile": "Ruby",
        "composer.json": "PHP",
        "mix.exs": "Elixir",
        "project.clj": "Clojure",
    }
    for path, name in ecosystems.items():
        if Path(path).exists() and name not in contexts:
            contexts.append(name)

    if contexts:
        return f"\n\n[Project Context: {', '.join(contexts)}]"
    return ""


class Flag:
    def __init__(
        self,
        aliases: Tuple[str, ...],
        text: Callable[[], str],
        summary: str,
        group: str,
        role: str = "",
    ) -> None:
        self.aliases = aliases
        self.text = text
        self.summary = summary
        self.group = group
        self.role = role


def render_help() -> str:
    lines = [
        "",
        "The user has just asked for help understanding the UserPromptSubmit hooks. Please display the following help message:",
        "Here are all available UserPromptSubmit hook flags:",
        "",
    ]
    current = ""
    for flag in FLAGS:
        if flag.group != current:
            if current:
                lines.append("")
            current = flag.group
            lines.append(GROUP_TITLES[current])
        aliases = ", ".join(f"-{alias}" for alias in flag.aliases)
        lines.append(f"- {aliases}    {flag.summary}")
    lines.extend(
        [
            "",
            "💡 COMMON COMBINATIONS",
            "Complex problem:     -u -p        (ultrathink + plan)",
            "Production feature:  -e -test -doc (standards + tests + docs)",
            "Code review:        -review -u    (review + deep thinking)",
            "Quick fix:           a short question or greeting, with no flags",
            "Debug issue:        -debug -v -u  (debug + verbose + ultrathink)",
            "",
            "Engineering standards are added once for substantial work. A prompt with no flags still gets them. Simple questions and greetings skip them.",
        ]
    )
    return "\n".join(lines)


FLAGS: Tuple[Flag, ...] = (
    Flag(
        ("u", "ultrathink"),
        ultrathink,
        "Ask for the deepest thinking and research on a complex problem",
        "thinking",
    ),
    Flag(
        ("th", "think_hard"),
        think_hard,
        "Enhanced thinking for challenging tasks",
        "thinking",
    ),
    Flag(("t", "think"), think, "Step-by-step thinking for standard problems", "thinking"),
    Flag(
        ("e", "eng", "standards"),
        engineering_standards,
        "Apply engineering standards (no shortcuts, production-ready)",
        "quality",
        role="standards",
    ),
    Flag(
        ("clean",),
        clean,
        "Follow clean code principles (SOLID, DRY, meaningful names)",
        "quality",
    ),
    Flag(("p", "plan"), plan, "Create detailed plan before implementation", "development"),
    Flag(
        ("v", "verbose"),
        verbose,
        "Include verbose explanations and detailed comments",
        "development",
    ),
    Flag(
        ("s", "sec", "security"),
        security,
        "Focus on security best practices",
        "development",
    ),
    Flag(("test",), test, "Include comprehensive unit tests", "development"),
    Flag(("doc",), doc, "Provide detailed documentation with examples", "development"),
    Flag(("perf",), perf, "Optimize for performance with benchmarks", "development"),
    Flag(("review",), review, "Critical code review mode", "development"),
    Flag(("refactor",), refactor, "Refactor for clarity and maintainability", "development"),
    Flag(("debug",), debug, "Systematic debugging approach", "development"),
    Flag(("api",), api, "API design best practices", "development"),
    Flag(
        ("ng", "no_guess"),
        no_guess,
        "Never guess; ask for clarification instead",
        "other",
    ),
    Flag(
        ("ctx", "context"),
        project_context,
        "Include project context (package managers, tools)",
        "other",
    ),
    Flag(("hh", "hhelp"), render_help, "Show this help message", "other", role="help"),
)


def index_flags(flags: Tuple[Flag, ...]) -> Dict[str, Flag]:
    index: Dict[str, Flag] = {}
    roles: Dict[str, List[str]] = {}
    for flag in flags:
        if flag.group not in GROUP_TITLES:
            raise RuntimeError(f"unknown flag group: {flag.group}")
        if not flag.summary.strip():
            raise RuntimeError(f"flag {flag.aliases!r} needs a help summary")
        if flag.role:
            roles.setdefault(flag.role, []).append(flag.aliases[0])
        for alias in flag.aliases:
            if not re.fullmatch(r"[a-z_]+", alias):
                raise RuntimeError(
                    f"flag alias {alias!r} must be lowercase letters or underscores"
                )
            if alias in index:
                raise RuntimeError(f"duplicate flag alias: {alias}")
            index[alias] = flag
    for role in ("standards", "help"):
        owners = roles.get(role, [])
        if len(owners) != 1:
            raise RuntimeError(f"expected one {role} flag, found {owners}")
    return index


BY_ALIAS = index_flags(FLAGS)


def parse_flags(prompt: str) -> Tuple[str, List[str]]:
    words = list(re.finditer(r"\S+", prompt))
    end = len(words)
    while end and re.fullmatch(r"-[a-zA-Z_]+", words[end - 1].group()):
        end -= 1
    flags = [word.group()[1:].lower() for word in words[end:]]
    return prompt[words[0].start() : words[end - 1].end()] if end else "", flags


def has_role(flags: List[str], role: str) -> bool:
    for flag in flags:
        spec = BY_ALIAS.get(flag)
        if spec is not None and spec.role == role:
            return True
    return False


# Missing standards on real work go unnoticed, and extra ones on a question do no harm.
# So only a prompt that clearly asks for no work goes without them.
GREETING = re.compile(
    r"((good|great|ok|okay)[ ,.!]+)*"
    r"(hi|hello|hey|morning|afternoon|evening|night|thanks|thank you|thx|bye)"
    r"([ ,.!]+(again|a lot|claude|so much|that works|there|very much))*[ ,.!]*"
)
# A verb that changes something, a request to Claude, or a second sentence.
WORK = re.compile(
    r"\b(add|convert|create|delete|fix|implement|migrate|move|refactor|remove|rename|replace|rewrite|write)\b"
    r"|\b(can|could|don't|will|would) (we|you) (?!(describe|explain|list|show|tell)\b)"
    r"|\b(how about|what if)\b|[.!?:;] ",
    re.ASCII,
)
# How a question starts. It also has to end with a question mark.
QUESTION = re.compile(
    r"(are|can|could|did|do|does|has|have|how|is|should|was|were"
    r"|what|when|where|which|who|whose|why|will|would)\b|\?",
    re.ASCII,
)
# A command or a question word, then at most five more words and no comma.
LOOKUP = re.compile(
    r"(cat|cd|describe|dir|explain|grep|how|list|ls|pwd|show me|tell me|what|what's|which|who|why)"
    r"( \S*[^\s,]){0,5}"
)


def should_apply_defaults(prompt: str) -> bool:
    text = " ".join(prompt.lower().split())
    if GREETING.fullmatch(text):
        return False
    question = QUESTION.match(text) and text.endswith("?")
    return bool(WORK.search(text)) or not (question or LOOKUP.fullmatch(text))


def get_git_info() -> str:
    try:
        branch = (
            subprocess.check_output(
                ["git", "branch", "--show-current"], stderr=subprocess.DEVNULL
            )
            .decode("utf-8", "replace")
            .strip()
        )
        if branch:
            return f"\n[Git Branch: {branch}]"
    except (subprocess.CalledProcessError, FileNotFoundError, OSError):
        pass
    return ""


def get_current_date() -> str:
    return f"\n[Current Date: {format_date(datetime.now())}]"


def write_log(enhancer: PromptEnhancer) -> None:
    if not ENABLE_LOGGING:
        return
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        log_file = LOG_DIR / "prompt_hooks.jsonl"
        # The log holds every prompt in full, so only its owner may read it.
        log_file.touch(mode=0o600)
        log_file.chmod(0o600)
        # One unbuffered write, so sessions that log at the same time do not mix their lines.
        line = json.dumps(enhancer.log_data) + "\n"
        with open(log_file, "ab", buffering=0) as handle:
            handle.write(line.encode())
    except (IOError, OSError, PermissionError):
        pass


def main() -> None:
    try:
        # Claude Code sends and reads UTF-8, whatever the locale says.
        sys.stdout.reconfigure(encoding="utf-8")
        input_data = json.load(sys.stdin.buffer)
        prompt: str = input_data.get("prompt", "")
        session_id: str = input_data.get("session_id", "unknown")

        enhancer = PromptEnhancer()
        enhancer.log_event("original_prompt", prompt)
        enhancer.log_event("session_id", session_id)

        clean_prompt, flags = parse_flags(prompt)
        enhancer.log_event("flags", flags)
        enhancer.log_event("clean_prompt", clean_prompt)

        if clean_prompt.strip() == "" and has_role(flags, "help"):
            enhancer.log_event("help_request", True)

        enhancer.add_context(get_current_date())
        git_info = get_git_info()
        if git_info:
            enhancer.add_context(git_info)

        if not has_role(flags, "help"):
            if should_apply_defaults(clean_prompt) and not has_role(flags, "standards"):
                enhancer.add_context(engineering_standards())
                enhancer.log_event("auto_applied_standards", True)

        applied: List[Flag] = []
        applied_flags: List[str] = []
        for flag in flags:
            spec = BY_ALIAS.get(flag)
            if spec and spec not in applied:
                enhancer.add_context(spec.text())
                applied.append(spec)
                applied_flags.append(flag)
        enhancer.log_event("applied_flags", applied_flags)

        if enhancer.contexts:
            output = "\n".join(enhancer.contexts)
            print(output)
            enhancer.log_event("injected_context", output)

        write_log(enhancer)
        sys.exit(0)
    except Exception as exc:
        print(f"[Hook Error: {str(exc)}]", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
