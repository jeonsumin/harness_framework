#!/usr/bin/env python3
"""PreToolUse and PermissionRequest guardrails for destructive shell commands."""

import json
import shlex
import sys


SHELL_SEPARATORS = ("&&", "||", ";", "|")
BROAD_RM_TARGETS = {
    "/",
    ".",
    "./",
    "*",
    "./*",
    "~",
    "$HOME",
    "${HOME}",
    ".git",
    "./.git",
    ".codex",
    "./.codex",
    "docs",
    "./docs",
    "phases",
    "./phases",
    "scripts",
    "./scripts",
}


def read_payload() -> dict:
    try:
        raw = sys.stdin.read()
        return json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError:
        return {}


def shell_tokens(command: str) -> list[str]:
    prepared = command
    for separator in SHELL_SEPARATORS:
        prepared = prepared.replace(separator, f" {separator} ")
    try:
        return shlex.split(prepared)
    except ValueError:
        return prepared.split()


def normalize_target(target: str) -> str:
    if target == ":/":
        return target
    return target.rstrip("/") or "/"


def option_has(option: str, short_name: str, long_name: str) -> bool:
    return option == long_name or (option.startswith("-") and not option.startswith("--") and short_name in option)


def rm_denial(tokens: list[str], index: int) -> str | None:
    options = []
    targets = []
    for token in tokens[index + 1 :]:
        if token in SHELL_SEPARATORS:
            break
        if token.startswith("-") and not targets:
            options.append(token)
        else:
            targets.append(token)

    recursive = any(option_has(option, "r", "--recursive") or option_has(option, "R", "--recursive") for option in options)
    force = any(option_has(option, "f", "--force") for option in options)
    if not (recursive and force):
        return None

    for target in targets:
        if normalize_target(target) in BROAD_RM_TARGETS:
            return f"Blocked destructive command: rm -rf {target}"
    return None


def git_denial(tokens: list[str], index: int) -> str | None:
    if index + 1 >= len(tokens):
        return None

    subcommand = tokens[index + 1]
    args = []
    for token in tokens[index + 2 :]:
        if token in SHELL_SEPARATORS:
            break
        args.append(token)

    if subcommand == "reset" and "--hard" in args:
        return "Blocked destructive command: git reset --hard"

    if subcommand == "clean":
        for arg in args:
            if arg.startswith("-") and ("f" in arg or arg == "--force"):
                return "Blocked destructive command: git clean with force"

    if subcommand == "checkout" and "--" in args:
        return "Blocked destructive command: git checkout --"

    if subcommand == "restore":
        targets = [arg for arg in args if not arg.startswith("-")]
        if any(normalize_target(target) in {".", "./", ":/"} for target in targets):
            return "Blocked destructive command: git restore of the worktree"

    return None


def find_delete_denial(tokens: list[str], index: int) -> str | None:
    args = []
    for token in tokens[index + 1 :]:
        if token in SHELL_SEPARATORS:
            break
        args.append(token)

    if "-delete" in args and any(normalize_target(arg) in {".", "./"} for arg in args):
        return "Blocked destructive command: find . -delete"
    return None


def denial_reason(command: str) -> str | None:
    tokens = shell_tokens(command)
    for index, token in enumerate(tokens):
        if token == "rm":
            denial = rm_denial(tokens, index)
        elif token == "git":
            denial = git_denial(tokens, index)
        elif token == "find":
            denial = find_delete_denial(tokens, index)
        else:
            denial = None

        if denial:
            return denial
    return None


def emit_denial(event_name: str, reason: str) -> None:
    if event_name == "PermissionRequest":
        output = {
            "hookSpecificOutput": {
                "hookEventName": "PermissionRequest",
                "decision": {
                    "behavior": "deny",
                    "message": reason,
                },
            }
        }
    else:
        output = {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": reason,
            }
        }
    print(json.dumps(output, ensure_ascii=False))


def main() -> int:
    payload = read_payload()
    if payload.get("tool_name") != "Bash":
        return 0

    command = payload.get("tool_input", {}).get("command", "")
    reason = denial_reason(command)
    if reason:
        emit_denial(payload.get("hook_event_name", "PreToolUse"), reason)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
