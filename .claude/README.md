# Claude Code configuration

This directory contains project-scoped Claude Code configuration.

- `agents/`: specialized subagent definitions (`*.md` with YAML frontmatter).
- `skills/`: reusable skills, each in its own directory with `SKILL.md`.
- `rules/`: persistent project rules; keep them focused and link to canonical docs.
- `hooks/`: optional hook scripts and implementation notes.
- `settings.json`: safe project-level settings baseline.

Claude Code hook event configuration belongs in `.claude/settings.json` (or user settings), not in an arbitrary `hooks.json`. Hook scripts may be stored in `.claude/hooks/` and referenced by settings when deliberately enabled. This project currently provides guidance but does not enable executable hooks by default.

Do not commit machine-specific permissions, secrets, tokens, or local paths.
