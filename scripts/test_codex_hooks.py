#!/usr/bin/env python3
"""Unit tests for project-local Codex hooks."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def run_hook(script: str, payload: dict, cwd: Path) -> subprocess.CompletedProcess:
    command = [sys.executable, str(ROOT / ".codex" / "hooks" / script)]
    if script.endswith(".sh"):
        command = ["bash", str(ROOT / ".codex" / "hooks" / script)]
    return subprocess.run(
        command,
        input=json.dumps(payload),
        text=True,
        capture_output=True,
        cwd=str(cwd),
    )


class CodexHookTests(unittest.TestCase):
    def test_session_start_adds_harness_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "AGENTS.md").write_text("# Rules\n", encoding="utf-8")
            (root / "docs").mkdir()
            (root / "docs" / "ADR.md").write_text("# ADR\n", encoding="utf-8")
            (root / "phases").mkdir()
            (root / "phases" / "index.json").write_text(
                json.dumps({"phases": [{"dir": "0-mvp", "status": "pending"}]}),
                encoding="utf-8",
            )

            result = run_hook(
                "session_start.py",
                {
                    "hook_event_name": "SessionStart",
                    "cwd": str(root),
                    "source": "startup",
                },
                root,
            )

        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        hook_output = output["hookSpecificOutput"]
        self.assertEqual(hook_output["hookEventName"], "SessionStart")
        self.assertIn("Harness workflow", hook_output["additionalContext"])
        self.assertIn("0-mvp: pending", hook_output["additionalContext"])

    def test_pre_tool_use_denies_destructive_git_reset(self):
        result = run_hook(
            "pre_tool_use_policy.py",
            {
                "hook_event_name": "PreToolUse",
                "tool_name": "Bash",
                "tool_input": {"command": "git reset --hard HEAD"},
            },
            ROOT,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        hook_output = output["hookSpecificOutput"]
        self.assertEqual(hook_output["hookEventName"], "PreToolUse")
        self.assertEqual(hook_output["permissionDecision"], "deny")
        self.assertIn("git reset --hard", hook_output["permissionDecisionReason"])

    def test_permission_request_denies_destructive_shell_request(self):
        result = run_hook(
            "pre_tool_use_policy.py",
            {
                "hook_event_name": "PermissionRequest",
                "tool_name": "Bash",
                "tool_input": {
                    "command": "rm -rf .",
                    "description": "delete the current tree",
                },
            },
            ROOT,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        decision = output["hookSpecificOutput"]["decision"]
        self.assertEqual(output["hookSpecificOutput"]["hookEventName"], "PermissionRequest")
        self.assertEqual(decision["behavior"], "deny")
        self.assertIn("rm -rf", decision["message"])

    def test_pre_tool_use_denies_repo_wide_git_restore(self):
        result = run_hook(
            "pre_tool_use_policy.py",
            {
                "hook_event_name": "PreToolUse",
                "tool_name": "Bash",
                "tool_input": {"command": "git restore :/"},
            },
            ROOT,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        self.assertEqual(output["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertIn("git restore", output["hookSpecificOutput"]["permissionDecisionReason"])

    def test_pre_tool_use_allows_benign_commands_without_output(self):
        result = run_hook(
            "pre_tool_use_policy.py",
            {
                "hook_event_name": "PreToolUse",
                "tool_name": "Bash",
                "tool_input": {"command": "python3 scripts/test_codex_hooks.py"},
            },
            ROOT,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "")

    def test_post_tool_use_adds_context_for_failed_verification(self):
        result = run_hook(
            "post_tool_use_review.py",
            {
                "hook_event_name": "PostToolUse",
                "tool_name": "Bash",
                "tool_input": {"command": "python3 -m unittest"},
                "tool_response": {"exit_code": 1},
            },
            ROOT,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        hook_output = output["hookSpecificOutput"]
        self.assertEqual(hook_output["hookEventName"], "PostToolUse")
        self.assertIn("verification command failed", hook_output["additionalContext"])

    def test_tdd_guard_denies_implementation_without_test(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "src").mkdir()
            result = run_hook(
                "tdd-guard.sh",
                {
                    "hook_event_name": "PreToolUse",
                    "tool_name": "apply_patch",
                    "tool_input": {
                        "command": "\n".join(
                            [
                                "*** Begin Patch",
                                "*** Add File: src/calculator.ts",
                                "+export const one = 1;",
                                "*** End Patch",
                            ]
                        )
                    },
                },
                root,
            )

        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        hook_output = output["hookSpecificOutput"]
        self.assertEqual(hook_output["hookEventName"], "PreToolUse")
        self.assertEqual(hook_output["permissionDecision"], "deny")
        self.assertIn("TDD GUARD", hook_output["permissionDecisionReason"])
        self.assertIn("calculator", hook_output["permissionDecisionReason"])

    def test_tdd_guard_allows_implementation_with_matching_test(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "src").mkdir()
            (root / "src" / "calculator.test.ts").write_text("test('one', () => {})\n", encoding="utf-8")
            result = run_hook(
                "tdd-guard.sh",
                {
                    "hook_event_name": "PreToolUse",
                    "tool_name": "apply_patch",
                    "tool_input": {
                        "command": "\n".join(
                            [
                                "*** Begin Patch",
                                "*** Add File: src/calculator.ts",
                                "+export const one = 1;",
                                "*** End Patch",
                            ]
                        )
                    },
                },
                root,
            )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "")

    def test_tdd_guard_allows_test_file_edits(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "src").mkdir()
            result = run_hook(
                "tdd-guard.sh",
                {
                    "hook_event_name": "PreToolUse",
                    "tool_name": "Write",
                    "tool_input": {"file_path": "src/calculator.test.ts"},
                },
                root,
            )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "")

    def test_hooks_json_registers_tdd_guard(self):
        hooks = json.loads((ROOT / ".codex" / "hooks.json").read_text(encoding="utf-8"))
        pre_tool_use = hooks["hooks"]["PreToolUse"]
        commands = [
            hook["command"]
            for entry in pre_tool_use
            for hook in entry["hooks"]
        ]
        self.assertTrue(any("tdd-guard.sh" in command for command in commands))


if __name__ == "__main__":
    unittest.main()
