"""Flag handlers must wear a single @staticmethod.

Commit 41f0840 stacked two @staticmethod decorators on FlagHandlers.help.
On Python 3.10 and later the method is still callable, so the hook appears
fine, but the attribute is a staticmethod object. Every other handler is a
function. A later edit that copies the stack stores the wrong object.
"""

import ast
import unittest
from pathlib import Path

HOOK = (
    Path(__file__).resolve().parents[1]
    / "hooks"
    / "UserPromptSubmit"
    / "ultimate-prompt-hook.py"
)


def stacked_staticmethods(source: str):
    tree = ast.parse(source)
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        count = sum(
            1
            for deco in node.decorator_list
            if isinstance(deco, ast.Name) and deco.id == "staticmethod"
        )
        if count > 1:
            found.append((node.lineno, node.name, count))
    return found


class StackedStaticmethodTest(unittest.TestCase):
    def test_handlers_use_one_staticmethod(self):
        stacked = stacked_staticmethods(HOOK.read_text())
        details = [
            f"{HOOK.name}:{line} {name} has {count} @staticmethod decorators"
            for line, name, count in stacked
        ]
        self.assertEqual(
            details,
            [],
            "Keep one @staticmethod. A second wrap stores a staticmethod "
            "object instead of the function the other handlers use.\n"
            + "\n".join(details),
        )


if __name__ == "__main__":
    unittest.main()
