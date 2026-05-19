#!/usr/bin/env python3
"""SessionStart hook that injects concise Harness repository context."""

import json
import os
import sys
from pathlib import Path


def read_payload() -> dict:
    try:
        raw = sys.stdin.read()
        return json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError:
        return {}


def find_repo_root(cwd: str) -> Path:
    start = Path(cwd or os.getcwd()).resolve()
    for candidate in (start, *start.parents):
        if (candidate / ".git").exists():
            return candidate
        if (candidate / "AGENTS.md").exists() and (candidate / "phases").exists():
            return candidate
    return start


def existing_guidance_files(root: Path) -> list[str]:
    candidates = [
        "AGENTS.md",
        "docs/ARCHITECTURE.md",
        "docs/ADR.md",
        "docs/PRD.md",
        ".claude/commands/harness.md",
        ".claude/commands/review.md",
    ]
    return [name for name in candidates if (root / name).exists()]


def phase_summary(root: Path) -> str:
    index_file = root / "phases" / "index.json"
    if not index_file.exists():
        return ""
    try:
        data = json.loads(index_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return ""

    entries = []
    for phase in data.get("phases", [])[:8]:
        directory = phase.get("dir")
        status = phase.get("status", "unknown")
        if directory:
            entries.append(f"{directory}: {status}")
    return ", ".join(entries)


def build_context(root: Path) -> str:
    lines = [
        "Repository context from .codex/hooks/session_start.py:",
        "- This repository uses the Harness workflow for planned phase/step work.",
        "- Before edits, inspect AGENTS.md plus relevant docs/ and phases/ files.",
        "- For new feature work, follow TDD: add or update tests before implementation.",
        "- When asked to run a phase, use: python3 scripts/execute.py <phase-dir>",
    ]

    guidance = existing_guidance_files(root)
    if guidance:
        lines.append("- Local guidance files: " + ", ".join(guidance))

    phases = phase_summary(root)
    if phases:
        lines.append("- Current Harness phases: " + phases)

    return "\n".join(lines)


def main() -> int:
    payload = read_payload()
    root = find_repo_root(payload.get("cwd", ""))
    output = {
        "hookSpecificOutput": {
            "hookEventName": "SessionStart",
            "additionalContext": build_context(root),
        }
    }
    print(json.dumps(output, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
