# Skill kit practices

Why this repo is laid out the way it is, what the evidence says, and what is still open. Written in December 2026 for the move from a Copilot prompt pack to a model-agnostic skill kit, Claude Code first. Each finding names its source; "untested" marks what has not been run here.

## Layout

| Path | Read by | Purpose |
|---|---|---|
| `skills/<name>/SKILL.md` | Every client | One Agent Skill per `/es-*` command. Moved from `.github/prompts/` with `git mv`, so history is kept. |
| `skills/<name>/agents/openai.yaml` | Codex | Keeps the 72 typed commands explicit-only in Codex. |
| `plugin.json` | Codex, VS Code, Copilot CLI | Agent Plugins 1.0 manifest. |
| `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` | Claude Code (VS Code also reads the first) | Claude plugin manifest and a one-plugin marketplace. |
| `.claude/settings.json` | Claude Code | Registers this folder as a local marketplace and enables the plugin. |
| `AGENTS.md` | Every client | Always-loaded repo rules, with pointers to the two docs below. |
| `CLAUDE.md` | Claude Code | Imports `AGENTS.md` and `docs/assistant-contract.md`. |
| `docs/assistant-contract.md` | Loaded each session | Former `.github/copilot-instructions.md`. |
| `docs/note-editing.md` | Read before editing notes or wiki | Former `.github/instructions/academic-notes.instructions.md`; its `applyTo` glob became the pointer condition in `AGENTS.md`. |

## Findings and the decisions they drove

### Packaging for every client

- Agent Plugins 1.0 requires a root `plugin.json` with `$schema`. Its fields are closed: `$schema`, `name`, `version`, `description`, `author`, `homepage`, `repository`, `license`, `keywords`, `extensions`. Skills are discovered from `skills/` by convention ([spec §5.2–5.3, §7.1](https://github.com/agentplugins/agent-plugins-spec/blob/main/spec/1.0.0.md)). **Decision:** root `plugin.json` has `$schema` and no `displayName`. `displayName` stays in `.claude-plugin/plugin.json`.
- VS Code detects the format from the manifest path: Agent Plugins 1.0 is `plugin.json` with `$schema`, and Claude is `.claude-plugin/plugin.json` ([VS Code agent plugin reference](https://code.visualstudio.com/docs/agents/reference/agent-plugin-reference)).
- Codex reads a root `plugin.json` and discovers root `skills/` without a manifest field; `.codex-plugin/plugin.json` is only a fallback ([OpenAI plugin packaging](https://developers.openai.com/plugins/build/plugins)). Repo-local Codex skills live in `.agents/skills/` ([Codex skills](https://developers.openai.com/codex/skills)). **Decision:** rely on the plugin, and do not duplicate 73 folders into `.agents/skills/`.
- A local `directory` marketplace in `extraKnownMarketplaces` takes `path`, which resolves against the repo's main checkout. The entry key must match the marketplace's `name`. It applies only after the folder is trusted, and a local directory marketplace needs no `claude plugin install` ([Claude Code plugins for a repo](https://code.claude.com/docs/en/plugins/org), [marketplace reference](https://code.claude.com/docs/en/plugins/marketplace-reference)). The docs show only absolute paths, so `"path": "."` is untested.

### Which skills the model can pick

- In Claude Code, `disable-model-invocation: true` "removes the skill from Claude's context entirely"; the user can still type `/name`. The listing keeps every name but drops descriptions when the budget (1% of context) runs out ([Claude Code skills](https://code.claude.com/docs/en/skills)).
- In Codex, `policy.allow_implicit_invocation: false` in `agents/openai.yaml` keeps a skill explicit-only. The skill list gets about 2% of context, descriptions are shortened first, and since 0.176.0 the default list shows only names and locations ([Codex skills](https://developers.openai.com/codex/skills)).
- Routing accuracy falls as a library grows. One study found a drop of up to 21% going from a few skills to 202, mostly from picking the wrong skill ([Skill Shadowing, arXiv 2605.24050](https://arxiv.org/abs/2605.24050)). Another found single-step routing accuracy decays logarithmically with library size across 15 frontier models, with broad "black-hole" skills capturing routes ([Scaling Laws of Skills, arXiv 2605.16508](https://arxiv.org/abs/2605.16508)). A third found that confusable sibling skills cut selection accuracy by 7–30% and that hierarchical routing beat a flat choice at 120 skills ([arXiv 2601.04748](https://arxiv.org/abs/2601.04748); preliminary, tested on GPT-4o and GPT-4o-mini).
- Skills that are never triggered do nothing: in Vercel's evals the skill went unused in 56% of cases ([Vercel](https://vercel.com/blog/agents-md-outperforms-skills-in-our-agent-evals)).

**Decision:** only `es-buddy` is model-invocable, in both Claude Code and Codex. It routes; the user types the command it names. This matches how the prompt pack worked. It also keeps 72 names and descriptions out of the model's choice set, which the routing studies show is where accuracy is lost.

### Skill text and always-loaded files

- Descriptions are written in the third person, say what the skill does and when to use it, and stay under 1,024 characters. Bodies stay under 500 lines, with references one level deep ([Anthropic skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)). OpenAI calls the description "part of the routing contract" ([Agents SDK skills post](https://developers.openai.com/blog/skills-agents-sdk)).
- Focused skills help, and exhaustive bundles help less: in SkillsBench, curated skills raised pass rates from 33.9% to 50.5% ([arXiv 2602.12670](https://arxiv.org/abs/2602.12670)).
- Repository context files "do not generally improve task success rates, while increasing inference cost by over 20%", and repository overviews were not helpful ([Evaluating AGENTS.md, arXiv 2602.11988](https://arxiv.org/abs/2602.11988)). Anthropic's guidance is "the smallest set of high-signal tokens" and just-in-time loading through file paths ([Effective context engineering](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents)). OpenAI's is that "a short, accurate `AGENTS.md` is more useful than a long file full of vague rules" ([Codex best practices](https://developers.openai.com/codex/learn/best-practices)).
- Rewording a skill changes behavior; formatting alone has moved accuracy by up to 76 points on small models ([swe-dev REFERENCES](https://github.com/RCSnyder/swe-dev/blob/main/REFERENCES.md#skill-text)). Anthropic advises creating evaluations before writing documentation, and testing with every model you plan to use ([best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)).

**Decisions:** skill bodies are unchanged except for the product name and paths. `docs/note-editing.md` loads only before editing notes, as its `applyTo` glob did under Copilot. `docs/assistant-contract.md` stays loaded every session, as Copilot loaded it, through an import in `CLAUDE.md` and a pointer in `AGENTS.md`.

## Open decisions

1. **Names.** Anthropic suggests gerunds; OpenAI suggests verb-led phrases; swe-dev uses verb-object names with no prefix. All three agree on one pattern across the kit. The `es-` prefix is kept for now: renaming 73 skills breaks every cross-reference. The docs also do not say what a bare plugin-skill name does when it matches a built-in such as `/export` or `/review`.
2. **Descriptions.** 72 descriptions are imperative command summaries with no `Use when`. They are out of the model's context today, so this matters only if a skill becomes model-invocable.
3. **Duplicated "Operating contract".** Every skill repeats the same block. No source tests duplicated blocks. The shadowing study found per-skill context overhead indistinguishable from zero, so this is a maintenance cost rather than a measured accuracy cost. Moving it changes what each skill loads, so test first.
4. **`AGENTS.md` length.** About 100 lines, plus the contract. The AGENTS.md study argues for cutting overviews the agent can discover by reading the repo, such as the folder map. Untested here.
5. **`tools/check-manifest.sh`** checks a `product_aliases` field that `manifest.json` has never had, so it fails on `main` too.
6. **VS Code settings.** `chat.useAgentsMdFile` and `chat.useClaudeMdFile` affect only the deprecated Local harness ([custom instructions reference](https://code.visualstudio.com/docs/agents/reference/custom-instructions-reference)).

## Cases to run before merging

Nothing below has been run.

1. Claude Code: open the repo, trust it, and type `/es-buddy`. Pass: the skill runs, and `/es-goal` appears in the `/` menu.
2. Claude Code: ask "I want to learn measure theory for my RL problem" without a slash command. Pass: `es-buddy` fires, or no skill fires; no other `es-*` skill fires on its own.
3. Codex: install the repo as a plugin and ask the same question. Pass: only `es-buddy` is invoked implicitly; `$es-goal` still works when typed.
4. VS Code with Copilot: install from the folder. Pass: the `/es-*` skills appear and `AGENTS.md` is applied.
5. In any client, edit a file in `wiki/`. Pass: the agent reads `docs/note-editing.md` first.

## Other sources read

- [Anthropic, Equipping agents for the real world with Agent Skills](https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills): progressive disclosure, and separating paths that are rarely used together.
- [VS Code agent skills reference](https://code.visualstudio.com/docs/agents/reference/agent-skills-reference): skill folders per harness (`.github/skills`, `.claude/skills`, `.agents/skills`) and the frontmatter VS Code supports.
- [GitHub changelog, Agent Plugins 1.0](https://blog.github.com/changelog/2026-08-12-agent-plugins-1-0-in-vs-code-copilot-cli-and-the-copilot-app/).
- [Agent Skills specification](https://agentskills.io/specification).
- Anthropic engineering 2026 posts found but not read: [Harness design for long-running application development](https://www.anthropic.com/research/harness-design-long-running-apps), [Scaling Managed Agents](https://www.anthropic.com/research/managed-agents), [The components of agent memory](https://www.anthropic.com/research/components-of-agent-memory). None is about skills or plugins.
