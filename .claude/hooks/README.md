# Hooks

Claude Code hooks are configured through the `hooks` key in `.claude/settings.json` (or user-level settings). This directory is reserved for reviewed hook scripts.

## Proposed future hooks

- `PreToolUse`: block dangerous/destructive shell commands or unauthorized cloud/deployment actions.
- `PostToolUse`: run formatters or lightweight checks after selected file edits.
- `Stop`: run a focused verification reminder/check before concluding a task.

## Safety requirements

1. Do not enable a hook until its behavior has been reviewed and approved.
2. Prefer deterministic, fast, local checks.
3. Never put credentials or secrets in hook scripts.
4. Do not make network, AWS, database mutation, Git commit, or deployment calls from hooks unless explicitly authorized.
5. Test hook behavior on a disposable fixture before enabling it.
6. Keep scripts executable only when required and document platform assumptions.

No hooks are active by default in this generated configuration.
