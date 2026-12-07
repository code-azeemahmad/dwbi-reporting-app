---
name: project-inspection
description: Inspect an existing repository before planning or changing it.
---

# Project Inspection Skill

## Workflow
1. Inspect the root tree and relevant source/configuration files.
2. Check Git branch, HEAD, staged/unstaged changes, and untracked files when Git exists.
3. Identify frontend/backend frameworks, dependency manifests, migrations, tests, Docker files, and CI.
4. Inspect environment variable names without printing secret values.
5. Compare observed state with `docs/` and list discrepancies.
6. Produce a concise report and propose the smallest next step.

## Guardrails
- Read-only unless the user explicitly authorizes changes.
- Do not run destructive commands, migrations, deployment, or cloud operations.
- Do not infer that a documented component exists in code.
