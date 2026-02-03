#!/usr/bin/env python3
"""
Claude Code Hook: Bash Command Validator
=========================================
PreToolUse hook for the Bash tool that auto-replaces bare `python`/`python3`
and `alembic` invocations with `uv run` equivalents.

Uses bashlex for proper AST parsing instead of fragile regex.

Configuration (.claude/settings.local.json):
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash",
        "hooks": [
          {
            "type": "command",
            "command": "uv run /path/to/scripts/claude/bash_validator.py"
          }
        ]
      }
    ]
  }
}
"""

from json import JSONDecodeError
from json import dumps as json_dumps
from json import load as json_load
from sys import exit as sys_exit
from sys import stderr, stdin
from typing import NamedTuple

from bashlex import parse as bash_parse
from bashlex.ast import node as AstNode
from bashlex.errors import ParsingError

UV_RUN_COMMANDS = frozenset({"python", "python3", "alembic"})


class Replacement(NamedTuple):
    start: int
    end: int
    old: str
    new: str


def find_commands(node: AstNode) -> list[AstNode]:
    """Recursively find all command nodes in the AST."""
    commands = []

    if node.kind == "command":
        commands.append(node)
        if hasattr(node, "parts"):
            for part in node.parts:
                commands.extend(find_commands(part))
    elif node.kind == "compound":
        for item in node.list:
            commands.extend(find_commands(item))
    elif node.kind == "pipeline":
        for part in node.parts:
            commands.extend(find_commands(part))
    elif node.kind == "list":
        for part in node.parts:
            commands.extend(find_commands(part))
    elif node.kind == "commandsubstitution":
        if node.command:
            commands.extend(find_commands(node.command))
    elif node.kind == "assignment":
        if hasattr(node, "parts"):
            for part in node.parts:
                commands.extend(find_commands(part))
    elif hasattr(node, "parts"):
        for part in node.parts:
            if hasattr(part, "kind"):
                commands.extend(find_commands(part))
    elif hasattr(node, "command") and node.command:
        commands.extend(find_commands(node.command))

    return commands


def get_command_name(cmd_node: AstNode) -> tuple[str, int, int] | None:
    """Extract the command name and its position from a command node."""
    for part in cmd_node.parts:
        if part.kind == "word":
            if "=" in part.word and not part.word.startswith("="):
                continue
            return (part.word, part.pos[0], part.pos[1])
    return None


def is_preceded_by_uv_run(command: str, start: int) -> bool:
    """Check if the python command is already preceded by 'uv run'."""
    prefix = command[:start].rstrip()
    return prefix.endswith("uv run")


def analyze_command(command: str) -> list[Replacement]:
    """
    Parse command and find python invocations to replace with uv run python.
    Returns list of replacements.
    """
    replacements: list[Replacement] = []

    try:
        parts = bash_parse(command)
    except ParsingError:
        return replacements

    for part in parts:
        for cmd_node in find_commands(part):
            result = get_command_name(cmd_node)
            if not result:
                continue

            name, start, end = result

            if name in UV_RUN_COMMANDS and not is_preceded_by_uv_run(command, start):
                replacements.append(
                    Replacement(start, end, name, f"uv run {name}")
                )

    return replacements


def apply_replacements(command: str, replacements: list[Replacement]) -> str:
    """Apply replacements in reverse order to preserve positions."""
    result = command
    for repl in sorted(replacements, key=lambda r: r.start, reverse=True):
        result = result[: repl.start] + repl.new + result[repl.end :]
    return result


def main():
    try:
        input_data = json_load(stdin)
    except JSONDecodeError as e:
        print(f"Error: Invalid JSON input: {e}", file=stderr)
        sys_exit(1)

    tool_name = input_data.get("tool_name", "")
    if tool_name != "Bash":
        sys_exit(0)

    tool_input = input_data.get("tool_input", {})
    command = tool_input.get("command", "")

    if not command:
        sys_exit(0)

    replacements = analyze_command(command)

    if replacements:
        modified_command = apply_replacements(command, replacements)

        summaries = []
        for repl in replacements:
            summaries.append(f"{repl.old} → uv run {repl.old}")

        output = {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "allow",
                "permissionDecisionReason": f"Replaced: {', '.join(set(summaries))}",
                "updatedInput": {"command": modified_command},
            }
        }
        print(json_dumps(output))

    sys_exit(0)


if __name__ == "__main__":
    main()
