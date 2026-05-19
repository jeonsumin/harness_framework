#!/usr/bin/env python3
"""PostToolUse hook that nudges failed verification commands back into context."""

import json
import sys


VERIFICATION_MARKERS = (
    "pytest",
    "unittest",
    "npm test",
    "npm run test",
    "npm run build",
    "npm run lint",
    "python3 scripts/test",
    "python scripts/test",
)


def read_payload() -> dict:
    try:
        raw = sys.stdin.read()
        return json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError:
        return {}


def exit_code(response: object) -> int | None:
    if not isinstance(response, dict):
        return None
    for key in ("exit_code", "exitCode", "returncode", "returnCode", "status"):
        value = response.get(key)
        if isinstance(value, int):
            return value
        if isinstance(value, str) and value.lstrip("-").isdigit():
            return int(value)
    return None


def is_verification_command(command: str) -> bool:
    lowered = command.lower()
    return any(marker in lowered for marker in VERIFICATION_MARKERS)


def main() -> int:
    payload = read_payload()
    if payload.get("tool_name") != "Bash":
        return 0

    command = payload.get("tool_input", {}).get("command", "")
    code = exit_code(payload.get("tool_response"))
    if code is None or code == 0 or not is_verification_command(command):
        return 0

    output = {
        "hookSpecificOutput": {
            "hookEventName": "PostToolUse",
            "additionalContext": (
                "The verification command failed. Inspect stdout/stderr, fix the cause, "
                "rerun the check, and do not mark a Harness step completed until it passes."
            ),
        }
    }
    print(json.dumps(output, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
