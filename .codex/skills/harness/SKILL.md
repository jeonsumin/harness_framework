---
name: harness
description: Plan, create, and execute Harness framework phase workflows in this repository. Use when the user asks to work with Harness phases, design implementation steps, create files under phases/, run scripts/execute.py, recover failed or blocked phase steps, or turn product and architecture docs into self-contained Codex step files.
---

# Harness

## Overview

Use this skill to operate this repository's Harness workflow: turn docs and decisions into self-contained phase step files, then run or recover those phases through `scripts/execute.py`.

## Workflow

### 1. Explore

Read the relevant repository guardrails before designing or executing work:

- `AGENTS.md`
- `docs/PRD.md`
- `docs/ARCHITECTURE.md`
- `docs/ADR.md`
- `docs/UI_GUIDE.md` when UI behavior or styling matters
- Existing `phases/index.json` and any related `phases/{task-name}/` files

Use parallel exploration only when the user explicitly authorizes agent delegation. Otherwise inspect the files directly.

### 2. Discuss Open Decisions

If implementation needs product, architecture, or sequencing decisions that cannot be inferred safely from the docs, present the concrete options and ask the user. Keep the discussion tied to files, modules, and acceptance criteria.

### 3. Design Steps

When the user asks for an implementation plan, draft multiple steps and request feedback before writing phase files unless the user explicitly asks to create the files immediately.

Design rules:

1. Keep scope minimal: one layer or module per step. Split steps when multiple modules or layers would change together.
2. Make each step self-contained: every step file must include all context needed by an independent Codex session. Do not refer to prior chat context.
3. Force preparation: list the docs and previously changed files the session must read before editing.
4. Specify interfaces at signature level: name files, classes, functions, inputs, outputs, and invariants, but leave ordinary implementation details to the executing agent.
5. Use executable acceptance criteria: prefer commands such as `npm run build`, `npm run test`, or the repository's actual verification commands.
6. Make warnings concrete: use "Do not do X. Reason: Y."
7. Name steps with kebab-case slugs such as `project-setup`, `api-layer`, or `auth-flow`.

### 4. Create Phase Files

After approval, create or update these files.

For `phases/index.json`, add the task if needed:

```json
{
  "phases": [
    {
      "dir": "0-mvp",
      "status": "pending"
    }
  ]
}
```

Use `status` values of `"pending"`, `"completed"`, `"error"`, or `"blocked"`. Do not add timestamps at creation time; `execute.py` records them.

For `phases/{task-name}/index.json`:

```json
{
  "project": "<project-name>",
  "phase": "<task-name>",
  "steps": [
    { "step": 0, "name": "project-setup", "status": "pending" },
    { "step": 1, "name": "core-types", "status": "pending" },
    { "step": 2, "name": "api-layer", "status": "pending" }
  ]
}
```

Rules:

- Match `phase` to the directory name.
- Start `steps[].step` at `0`.
- Use kebab-case for `steps[].name`.
- Initialize all statuses as `"pending"`.
- Let `execute.py` write `created_at`, `started_at`, `completed_at`, `failed_at`, and `blocked_at`.
- When a Codex session completes a step, it should add a concise `summary` that names useful outputs and decisions for following steps.

For each `phases/{task-name}/step{N}.md`, use this structure:

```markdown
# Step {N}: {name}

## 읽어야 할 파일

먼저 아래 파일들을 읽고 프로젝트의 아키텍처와 설계 의도를 파악하라:

- `/docs/ARCHITECTURE.md`
- `/docs/ADR.md`
- {이전 step에서 생성/수정된 파일 경로}

이전 step에서 만들어진 코드를 꼼꼼히 읽고, 설계 의도를 이해한 뒤 작업하라.

## 작업

{구체적인 구현 지시. 파일 경로, 클래스/함수 시그니처, 로직 설명을 포함한다. 코드 스니펫은 인터페이스/시그니처 수준만 제시하고, 핵심 규칙은 명확히 적는다.}

## Acceptance Criteria

```bash
npm run build
npm run test
```

## 검증 절차

1. 위 AC 커맨드를 실행한다.
2. 아키텍처 체크리스트를 확인한다:
   - ARCHITECTURE.md 디렉토리 구조를 따르는가?
   - ADR 기술 스택을 벗어나지 않았는가?
   - AGENTS.md CRITICAL 규칙을 위반하지 않았는가?
3. 결과에 따라 `phases/{task-name}/index.json`의 해당 step을 업데이트한다:
   - 성공 -> `"status": "completed"`, `"summary": "산출물 한 줄 요약"`
   - 수정 3회 시도 후에도 실패 -> `"status": "error"`, `"error_message": "구체적 에러 내용"`
   - 사용자 개입 필요 -> `"status": "blocked"`, `"blocked_reason": "구체적 사유"` 후 즉시 중단

## 금지사항

- {이 step에서 하지 말아야 할 것. "X를 하지 마라. 이유: Y" 형식}
- 기존 테스트를 깨뜨리지 마라.
```

Adjust acceptance commands to the actual project. For non-Node repositories, replace `npm` commands with the repository's real build, lint, or test commands.

### 5. Execute

Run phases with:

```bash
python3 scripts/execute.py {task-name}
python3 scripts/execute.py {task-name} --push
```

`execute.py` handles branch creation, guardrail injection from `AGENTS.md` and `docs/*.md`, context accumulation from completed step summaries, up to three self-correction retries, separated code and metadata commits, and timestamps.

### 6. Recover

For an `"error"` step, set that step's `status` back to `"pending"`, remove `error_message`, then rerun the task.

For a `"blocked"` step, resolve the `blocked_reason`, set `status` back to `"pending"`, remove `blocked_reason`, then rerun the task.
