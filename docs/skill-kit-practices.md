# Skill kit practices

Why this repo is laid out the way it is, and what is still open. Written December 2026 for the move from a Copilot prompt pack to a model-agnostic skill kit.

## What changed

| Before | After | Why |
|---|---|---|
| `.github/prompts/es-*.prompt.md` (Copilot only) | `skills/es-*/SKILL.md` | Agent Skills is an open format read by Claude Code, Codex, VS Code, and Copilot CLI. History is kept with `git mv`. |
| `.github/copilot-instructions.md` | `docs/assistant-contract.md`, linked from `AGENTS.md` | `AGENTS.md` is the one file every client reads. |
| `.github/instructions/academic-notes.instructions.md` | `docs/note-editing.md`, linked from `AGENTS.md` | `applyTo` globs are Copilot only. |
| No Claude entry point | `CLAUDE.md` imports `@AGENTS.md`; `.claude/settings.json` enables the plugin | Claude Code first, with one source of rules. |
| No plugin manifests | `plugin.json`, `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` | Same three manifests as swe-dev, so the kit installs into any workspace. |

## Practices adopted from swe-dev

- One job per skill, in `skills/<name>/SKILL.md`, with `name` equal to the folder name.
- Identical name, version, and description in all three manifests.
- Skills other than the router set `disable-model-invocation: true`. The prompt pack's commands were typed by the user, so this keeps that behavior and keeps 72 descriptions out of every session's context. `es-buddy` stays model-invocable and has a `Use when … Not for …` description.
- Skill bodies are unchanged apart from the product name and paths. Rewording a skill changes behavior and needs a test first.

## Open decisions

1. **Names.** swe-dev uses verb-object names with no product prefix. Renaming 73 skills breaks muscle memory and every cross-reference, and some bare names would collide with built-in commands (`/export`, `/review`). The `es-` prefix is kept for now.
2. **Descriptions.** 72 descriptions still describe a command, not when to use it. They need `Use when … Not for …` text only if any skill becomes model-invocable.
3. **Duplicated "Operating contract".** Every skill repeats the same block. One copy in `docs/assistant-contract.md` would follow "one meaning, one place", but it changes what each skill loads; test before changing.
4. **Codex repo-local discovery.** Codex scans `.agents/skills/`. This branch relies on the plugin manifest instead of duplicating 73 folders.
5. **`tools/check-manifest.sh`.** It checks a `product_aliases` field that `manifest.json` has never had, so it fails on `main` too.

## Sources

- Agent Skills specification: https://agentskills.io/specification
- Claude Code, plugins for a repository (`extraKnownMarketplaces`, `enabledPlugins`): https://code.claude.com/docs/en/plugins/org
- Codex skills (`.agents/skills`, name and description required): https://developers.openai.com/codex/skills
- swe-dev conventions: https://github.com/RCSnyder/swe-dev (`AGENTS.md`, `REFERENCES.md`)
