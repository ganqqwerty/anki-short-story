"""Rule 15 — Every story command dispatch prefix has a matching Svelte sender.

Prevents drift between Python command handlers and the Svelte bridge.
If a pycmd prefix exists in handle_story_command() but no Svelte file sends it,
the handler is dead code.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

ADDON_DIR = Path(__file__).resolve().parent.parent.parent / "addon" / "anki_short_story"
STORY_UI_SRC = Path(__file__).resolve().parent.parent.parent / "story_ui" / "src"

COMMANDS_MODULE = ADDON_DIR / "story_dialog_commands.py"
BRIDGE_TS = STORY_UI_SRC / "lib" / "bridge.ts"
LOGGER_TS = STORY_UI_SRC / "lib" / "logger.ts"


def _extract_dispatch_prefixes() -> set[str]:
    """Extract all cmd.startswith("prefix") strings from handle_story_command()."""
    source = COMMANDS_MODULE.read_text(encoding="utf-8")
    tree = ast.parse(source)

    prefixes: set[str] = set()

    for node in ast.walk(tree):
        # Match: if cmd.startswith("xxx:")
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "startswith"
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "cmd"
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
        ):
            prefixes.add(node.args[0].value)

        # Match: if cmd == "xxx"
        if (
            isinstance(node, ast.Compare)
            and isinstance(node.left, ast.Name)
            and node.left.id == "cmd"
            and len(node.ops) == 1
            and isinstance(node.ops[0], ast.Eq)
            and len(node.comparators) == 1
            and isinstance(node.comparators[0], ast.Constant)
            and isinstance(node.comparators[0].value, str)
        ):
            prefixes.add(node.comparators[0].value)

    return prefixes


def _extract_bridge_commands() -> set[str]:
    """Extract all command strings sent via sendBridgeCommand() in Svelte source."""
    commands: set[str] = set()

    for ts_file in [BRIDGE_TS, LOGGER_TS]:
        if not ts_file.exists():
            continue
        text = ts_file.read_text(encoding="utf-8")
        # Match sendBridgeCommand("xxx") — literal strings
        for m in re.finditer(r'sendBridgeCommand\("([^"]+)"\)', text):
            commands.add(m.group(1))
        # Match sendBridgeCommand(`prefix:${...}`) — template literals (may span lines)
        for m in re.finditer(r"sendBridgeCommand\(\s*`([^`]+)`", text, re.DOTALL):
            template = m.group(1)
            prefix = template.split("${")[0]
            commands.add(prefix)

    return commands


def _extract_op_handler_keys() -> set[str]:
    """Extract all keys from the _OP_HANDLERS dict literal."""
    source = COMMANDS_MODULE.read_text(encoding="utf-8")
    tree = ast.parse(source)

    keys: set[str] = set()
    for node in ast.walk(tree):
        dict_value: ast.Dict | None = None
        # Plain assignment: _OP_HANDLERS = {...}
        if (
            isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
            and node.targets[0].id == "_OP_HANDLERS"
            and isinstance(node.value, ast.Dict)
        ):
            dict_value = node.value
        # Annotated assignment: _OP_HANDLERS: dict[...] = {...}
        if (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id == "_OP_HANDLERS"
            and node.value is not None
            and isinstance(node.value, ast.Dict)
        ):
            dict_value = node.value

        if dict_value is not None:
            for key in dict_value.keys:
                if isinstance(key, ast.Constant) and isinstance(key.value, str):
                    keys.add(key.value)
    return keys


class TestStoryCommandCoverage:
    """Every Python dispatch prefix must have a matching Svelte sender."""

    def test_all_dispatch_prefixes_have_svelte_senders(self) -> None:
        """Each cmd.startswith/cmd== prefix in handle_story_command matches a bridge sender."""
        py_prefixes = _extract_dispatch_prefixes()
        svelte_commands = _extract_bridge_commands()

        assert py_prefixes, "No dispatch prefixes found — parsing may be broken"
        assert svelte_commands, "No bridge commands found — parsing may be broken"

        for prefix in py_prefixes:
            found = any(
                cmd.startswith(prefix) or prefix.startswith(cmd)
                for cmd in svelte_commands
            )
            assert found, (
                f"Dispatch prefix {prefix!r} in handle_story_command() "
                f"has no matching sendBridgeCommand() call in bridge.ts or logger.ts. "
                f"Known bridge commands: {sorted(svelte_commands)}"
            )

    def test_op_handlers_have_matching_functions(self) -> None:
        """Every key in _OP_HANDLERS has a corresponding _op_ function."""
        source = COMMANDS_MODULE.read_text(encoding="utf-8")
        op_keys = _extract_op_handler_keys()

        assert op_keys, "No _OP_HANDLERS keys found"

        for op_name in op_keys:
            fn_name = f"_op_{op_name}"
            assert f"def {fn_name}(" in source, (
                f"_OP_HANDLERS has key {op_name!r} but no {fn_name}() function found"
            )

    def test_no_unexpected_prefixes(self) -> None:
        """Sanity check: we expect a known set of prefixes."""
        prefixes = _extract_dispatch_prefixes()
        expected = {
            "open_browser:", "open_settings", "toggle_view_mode",
            "async_cmd:", "frontend_log:", "tts_download:",
        }
        assert prefixes == expected, (
            f"Unexpected dispatch prefixes.\n"
            f"  Found:    {sorted(prefixes)}\n"
            f"  Expected: {sorted(expected)}\n"
            f"  If you added a new command, update this test AND add a bridge.ts sender."
        )
