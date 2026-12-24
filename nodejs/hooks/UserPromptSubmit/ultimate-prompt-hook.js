import { appendFileSync, chmodSync, existsSync, mkdirSync } from "fs";
import { join } from "path";
import { homedir } from "os";
import { execSync } from "child_process";
import { text } from "stream/consumers";

const ENABLE_LOGGING = true;
const LOG_DIR = join(homedir(), ".claude", "logs");

const GROUP_TITLES = {
  thinking: "🧠 THINKING MODES",
  quality: "🏗️ QUALITY & STANDARDS",
  development: "💻 DEVELOPMENT MODES",
  other: "🔧 OTHER OPTIONS",
};

class PromptEnhancer {
  constructor() {
    const now = new Date();
    this.contexts = [];
    this.logData = {
      timestamp: now.toISOString(),
      formatted_date: formatDate(now),
    };
  }

  addContext(context) {
    if (context && context.trim()) {
      this.contexts.push(context.trim());
    }
  }

  logEvent(key, value) {
    this.logData[key] = value;
  }
}

function ultrathink() {
  return (
    "\n\nUse the maximum amount of ultrathink. Take all the time you need. " +
    "It's much better if you do too much research and thinking than not enough."
  );
}

function engineeringStandards() {
  return `

Follow the project's principal engineering standards. No shortcuts, stubs, or hardcoded values. We build it right the first time: clean, robust, and production ready. No halfway measures.

Keep it tight. Use the simplest solution that meets the need with high quality. Do not overengineer. Do not create new files, layers, or abstractions unless they are clearly necessary. Every line of code should earn its place. Simplicity is earned through understanding, not guesswork.

Make it clean. Make it count.

If you encounter uncertainty, lack context, or are not confident in the solution, stop. Do not guess or make things up. It is not only okay, it is expected, to ask for clarification or help. Excellence includes knowing when to pause.`;
}

function thinkHard() {
  return "\n\nThink hard about this problem. Consider multiple approaches and evaluate trade-offs before implementing.";
}

function think() {
  return "\n\nThink step by step through this problem before implementing.";
}

function plan() {
  return "\n\nCreate a detailed plan before starting implementation. Break down the task into clear steps and identify potential challenges.";
}

function verbose() {
  return "\n\nBe verbose in your explanations. Include detailed comments explaining the why behind decisions, not just the what.";
}

function security() {
  return "\n\nFocus on security best practices. Consider potential vulnerabilities, input validation, authentication, and data protection.";
}

function test() {
  return "\n\nInclude comprehensive unit tests for all functionality. Follow TDD principles where appropriate. Tests should be clear, focused, and cover edge cases.";
}

function doc() {
  return "\n\nProvide detailed documentation with examples. Include docstrings, type hints, and usage examples. Documentation should be clear to someone unfamiliar with the codebase.";
}

function perf() {
  return "\n\nOptimize for performance. Consider algorithmic complexity, memory usage, and potential bottlenecks. Include benchmarks where relevant.";
}

function review() {
  return "\n\nReview this code critically. Look for bugs, code smells, performance issues, security vulnerabilities, and suggest improvements. Be thorough but constructive.";
}

function refactor() {
  return "\n\nRefactor for clarity and maintainability. Improve naming, reduce complexity, eliminate duplication, and enhance readability without changing functionality.";
}

function research() {
  return "\n\nConduct internet research of the problem to identify the best solution to the problem. Use the appropriate tools and plugins to help you with the research. Only use sites that are trusted and use https or other secure protocols.";
}

function debug() {
  return "\n\nDebug systematically. Add logging, check assumptions, trace execution flow, and identify the root cause before proposing fixes.";
}

function api() {
  return "\n\nFollow REST/GraphQL best practices. Design clear, consistent, and well-documented APIs. Consider versioning, error handling, and client developer experience.";
}

function clean() {
  return "\n\nApply clean code principles: meaningful names, small functions, single responsibility, DRY, and SOLID principles. Code should be self-documenting.";
}

function noGuess() {
  return "\n\nDo not guess or make assumptions. If something is unclear or you lack necessary context, stop and ask for clarification. It's better to ask than to implement incorrectly.";
}

function projectContext() {
  const contexts = [];
  const pythonFiles = ["pyproject.toml", "setup.py", "requirements.txt", "environment.yml"];
  const pythonTools = {
    "uv.lock": "uv",
    "poetry.lock": "Poetry",
    "Pipfile.lock": "Pipenv",
    ".venv": "venv",
    "conda-meta": "Conda",
  };

  if (pythonFiles.some((file) => existsSync(file))) {
    const tools = [];
    for (const [file, tool] of Object.entries(pythonTools)) {
      if (existsSync(file)) {
        tools.push(tool);
      }
    }
    contexts.push(tools.length ? `Python (${tools.join(", ")})` : "Python");
  }

  if (existsSync("package.json")) {
    if (existsSync("yarn.lock")) {
      contexts.push("Node.js (Yarn)");
    } else if (existsSync("pnpm-lock.yaml")) {
      contexts.push("Node.js (pnpm)");
    } else if (existsSync("bun.lock") || existsSync("bun.lockb")) {
      contexts.push("Node.js (Bun)");
    } else {
      contexts.push("Node.js (npm)");
    }
  }

  const ecosystems = {
    "Cargo.toml": "Rust",
    "go.mod": "Go",
    "pom.xml": "Java (Maven)",
    "build.gradle": "Java (Gradle)",
    "build.gradle.kts": "Java (Gradle)",
    Gemfile: "Ruby",
    "composer.json": "PHP",
    "mix.exs": "Elixir",
    "project.clj": "Clojure",
  };
  for (const [file, ecosystem] of Object.entries(ecosystems)) {
    if (existsSync(file) && !contexts.includes(ecosystem)) {
      contexts.push(ecosystem);
    }
  }

  if (contexts.length) {
    return `\n\n[Project Context: ${contexts.join(", ")}]`;
  }
  return "";
}

function flag(aliases, text, summary, group, role = "") {
  return { aliases, text, summary, group, role };
}

function renderHelp() {
  const lines = [
    "",
    "The user has just asked for help understanding the UserPromptSubmit hooks. Please display the following help message:",
    "Here are all available UserPromptSubmit hook flags:",
    "",
  ];
  let current = "";
  for (const flag of FLAGS) {
    if (flag.group !== current) {
      if (current) {
        lines.push("");
      }
      current = flag.group;
      lines.push(GROUP_TITLES[current]);
    }
    const aliases = flag.aliases.map((alias) => `-${alias}`).join(", ");
    lines.push(`- ${aliases}    ${flag.summary}`);
  }
  lines.push(
    "",
    "💡 COMMON COMBINATIONS",
    "Complex problem:     -u -p        (ultrathink + plan)",
    "Production feature:  -e -test -doc (standards + tests + docs)",
    "Code review:        -review -u    (review + deep thinking)",
    "Quick fix:           a short question or greeting, with no flags",
    "Debug issue:        -debug -v -u  (debug + verbose + ultrathink)",
    "",
    "Engineering standards are added once for substantial work. A prompt with no flags still gets them. Simple questions and greetings skip them.",
  );
  return lines.join("\n");
}

const FLAGS = [
  flag(["u", "ultrathink"], ultrathink, "Ask for the deepest thinking and research on a complex problem", "thinking"),
  flag(["th", "think_hard"], thinkHard, "Enhanced thinking for challenging tasks", "thinking"),
  flag(["t", "think"], think, "Step-by-step thinking for standard problems", "thinking"),
  flag(["e", "eng", "standards"], engineeringStandards, "Apply engineering standards (no shortcuts, production-ready)", "quality", "standards"),
  flag(["clean"], clean, "Follow clean code principles (SOLID, DRY, meaningful names)", "quality"),
  flag(["p", "plan"], plan, "Create detailed plan before implementation", "development"),
  flag(["v", "verbose"], verbose, "Include verbose explanations and detailed comments", "development"),
  flag(["s", "sec", "security"], security, "Focus on security best practices", "development"),
  flag(["test"], test, "Include comprehensive unit tests", "development"),
  flag(["doc"], doc, "Provide detailed documentation with examples", "development"),
  flag(["perf"], perf, "Optimize for performance with benchmarks", "development"),
  flag(["review"], review, "Critical code review mode", "development"),
  flag(["refactor"], refactor, "Refactor for clarity and maintainability", "development"),
  flag(["debug"], debug, "Systematic debugging approach", "development"),
  flag(["api"], api, "API design best practices", "development"),
  flag(["r", "research"], research, "Conduct internet research of the problem and the solution to the problem", "development"),
  flag(["ng", "no_guess"], noGuess, "Never guess; ask for clarification instead", "other"),
  flag(["ctx", "context"], projectContext, "Include project context (package managers, tools)", "other"),
  flag(["hh", "hhelp"], renderHelp, "Show this help message", "other", "help"),
];

function indexFlags(flags) {
  // No prototype, so a prompt ending in -constructor finds no flag.
  const index = Object.create(null);
  const roles = {};
  for (const item of flags) {
    if (!Object.prototype.hasOwnProperty.call(GROUP_TITLES, item.group)) {
      throw new Error(`unknown flag group: ${item.group}`);
    }
    if (!item.summary.trim()) {
      throw new Error(`flag ${item.aliases.join(",")} needs a help summary`);
    }
    if (item.role) {
      if (!roles[item.role]) {
        roles[item.role] = [];
      }
      roles[item.role].push(item.aliases[0]);
    }
    for (const alias of item.aliases) {
      if (!/^[a-z_]+$/.test(alias)) {
        throw new Error(`flag alias ${alias} must be lowercase letters or underscores`);
      }
      if (Object.prototype.hasOwnProperty.call(index, alias)) {
        throw new Error(`duplicate flag alias: ${alias}`);
      }
      index[alias] = item;
    }
  }
  for (const role of ["standards", "help"]) {
    const owners = roles[role] || [];
    if (owners.length !== 1) {
      throw new Error(`expected one ${role} flag, found ${owners.join(",")}`);
    }
  }
  return index;
}

const BY_ALIAS = indexFlags(FLAGS);

function formatDate(date) {
  const months = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
  return `${months[date.getMonth()]} ${date.getDate()}, ${date.getFullYear()}`;
}

function parseFlags(prompt) {
  const words = [...prompt.matchAll(/\S+/g)];
  const isFlag = (word) => /^-[a-zA-Z_]+$/.test(word[0]);
  let start = 0;
  let end = words.length;
  while (end > 0 && isFlag(words[end - 1])) {
    end -= 1;
  }
  while (start < end && isFlag(words[start])) {
    start += 1;
  }
  const flags = [...words.slice(end), ...words.slice(0, start)].map((word) => word[0].slice(1).toLowerCase());
  if (end === 0) {
    return ["", flags];
  }
  const last = words[end - 1];
  return [prompt.slice(words[start].index, last.index + last[0].length), flags];
}

function hasRole(flags, role) {
  return flags.some((alias) => {
    const spec = BY_ALIAS[alias];
    return spec && spec.role === role;
  });
}

// Missing standards on real work go unnoticed, and extra ones on a question do no harm.
// So only a prompt that clearly asks for no work goes without them.
const GREETING =
  /^((good|great|ok|okay)[ ,.!]+)*(hi|hello|hey|morning|afternoon|evening|night|thanks|thank you|thx|bye)([ ,.!]+(again|a lot|claude|so much|that works|there|very much))*[ ,.!]*$/;
// A verb that changes something, a request to Claude, or a second sentence.
const WORK =
  /\b(add|convert|create|delete|fix|implement|migrate|move|refactor|remove|rename|replace|rewrite|write)\b|\b(can|could|don't|will|would) (we|you) (?!(describe|explain|list|show|tell)\b)|\b(how about|what if)\b|[.!?:;] /;
// How a question starts. It also has to end with a question mark.
const QUESTION =
  /^((are|can|could|did|do|does|has|have|how|is|should|was|were|what|when|where|which|who|whose|why|will|would)\b|\?)/;
// A command or a question word, then at most five more words and no comma.
const LOOKUP =
  /^(cat|cd|describe|dir|explain|grep|how|list|ls|pwd|show me|tell me|what|what's|which|who|why)( \S*[^\s,]){0,5}$/;

function shouldApplyDefaults(prompt) {
  const text = prompt.toLowerCase().split(/\s+/).join(" ");
  if (GREETING.test(text)) {
    return false;
  }
  const question = QUESTION.test(text) && text.endsWith("?");
  return WORK.test(text) || !(question || LOOKUP.test(text));
}

function getGitInfo() {
  try {
    const branch = execSync("git branch --show-current", {
      stdio: ["pipe", "pipe", "ignore"],
    })
      .toString()
      .trim();
    if (branch) {
      return `\n[Git Branch: ${branch}]`;
    }
  } catch {
    return "";
  }
  return "";
}

function getCurrentDate() {
  return `\n[Current Date: ${formatDate(new Date())}]`;
}

function writeLog(enhancer) {
  if (!ENABLE_LOGGING) {
    return;
  }
  try {
    mkdirSync(LOG_DIR, { recursive: true });
    const logFile = join(LOG_DIR, "prompt_hooks.jsonl");
    // The log holds every prompt in full, so only its owner may read it.
    appendFileSync(logFile, "", { mode: 0o600 });
    chmodSync(logFile, 0o600);
    appendFileSync(logFile, JSON.stringify(enhancer.logData) + "\n");
  } catch {
    return;
  }
}

export const main = async () => {
  try {
    // Wait for the whole prompt. A synchronous read of process.stdin.fd fails
    // with EAGAIN when the prompt is long or arrives late.
    const raw = await text(process.stdin);
    const inputData = JSON.parse(raw);
    const prompt = inputData.prompt || "";
    const sessionId = inputData.session_id || "unknown";

    const enhancer = new PromptEnhancer();
    enhancer.logEvent("original_prompt", prompt);
    enhancer.logEvent("session_id", sessionId);

    if (prompt.trim().toLowerCase() === "hh") {
      enhancer.addContext(getCurrentDate());
      enhancer.addContext(renderHelp());
      enhancer.logEvent("flags", ["hh"]);
      enhancer.logEvent("clean_prompt", "");
      enhancer.logEvent("help_request", true);
      enhancer.logEvent("applied_flags", ["hh"]);
      if (enhancer.contexts.length) {
        const output = enhancer.contexts.join("\n");
        process.stdout.write(output);
        enhancer.logEvent("injected_context", output);
      }
      writeLog(enhancer);
      process.exit(0);
    }

    const [cleanPrompt, flags] = parseFlags(prompt);
    enhancer.logEvent("flags", flags);
    enhancer.logEvent("clean_prompt", cleanPrompt);

    if (cleanPrompt.trim() === "" && hasRole(flags, "help")) {
      enhancer.logEvent("help_request", true);
    }

    enhancer.addContext(getCurrentDate());
    const gitInfo = getGitInfo();
    if (gitInfo) {
      enhancer.addContext(gitInfo);
    }

    if (!hasRole(flags, "help")) {
      if (shouldApplyDefaults(cleanPrompt) && !hasRole(flags, "standards")) {
        enhancer.addContext(engineeringStandards());
        enhancer.logEvent("auto_applied_standards", true);
      }
    }

    const applied = new Set();
    const appliedFlags = [];
    for (const alias of flags) {
      const spec = BY_ALIAS[alias];
      if (spec && !applied.has(spec)) {
        enhancer.addContext(spec.text());
        applied.add(spec);
        appliedFlags.push(alias);
      }
    }
    enhancer.logEvent("applied_flags", appliedFlags);

    if (enhancer.contexts.length) {
      const output = enhancer.contexts.join("\n");
      process.stdout.write(output);
      enhancer.logEvent("injected_context", output);
    }

    writeLog(enhancer);
    process.exit(0);
  } catch (error) {
    process.stderr.write(`[Hook Error: ${error.message}]\n`);
    process.exit(1);
  }
};

main();
