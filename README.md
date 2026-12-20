# Educational Study Kit

Learn just enough of a hard subject to solve one real problem, and prove to yourself that you can.

It is a set of `/es-*` slash commands for Claude Code (Codex, VS Code and Copilot CLI work too). Your notes are markdown files and git keeps the history. There is no server and no database.

## Start here (5 minutes)

1. Clone the kit and open Claude Code in it:

   ```bash
   git clone https://github.com/RCSnyder/educational-study-kit
   cd educational-study-kit
   claude
   ```

2. When Claude Code asks whether to trust the folder, say yes. That turns on the `/es-*` commands.
3. Type `/es-buddy`. It reads where you are and names your next command.

`/es-buddy` missing? Run `/plugin marketplace add ./`, then `/plugin install educational-study-kit@educational-study-kit`.
Using Codex? Copy `skills/` to `.agents/skills/`.

## The loop

This is the whole method. Pin a goal once, then repeat five steps until the goal is met.

```text
/es-goal <the problem you want to solve>              once per goal

┌─> 1. FEED      put a source in raw/  →  /es-ingest raw/<file>
│   2. PRACTICE  /es-problem <topic>  →  solve it yourself  →  /es-solve <your attempt>
│   3. AUDIT     /es-falsify <page>  →  /es-audit <page>
│   4. CHECK     /es-explain-back <topic>        explain it without looking
│   5. DECIDE    /es-goodenough <topic> for <goal>
│                   good enough  →  stop, or pin a sharper goal
└────────────────   not yet      →  back to 1

Lost at any step:  /es-buddy
After each step:   commit. The agent proposes the message; you run git commit.
```

Example goal: `/es-goal I want to understand the Laplace equation well enough to solve standard boundary-value problems in 2D and 3D`. The [worked first session](docs/guide.md#your-first-session--concrete-walkthrough) runs that goal through the whole loop.

### What each step gives you

| Step        | You end up with                                                                                              |
| ----------- | ------------------------------------------------------------------------------------------------------------ |
| Goal        | `notes/<goal>-query.md` with your goal word for word. You fill in "what done looks like" and "out of scope". |
| 1. Feed     | Draft pages in `wiki/`. Each claim points back to the part of `raw/` it came from.                           |
| 2. Practice | Your solution, saved by you in `problems/<name>.md`.                                                         |
| 3. Audit    | The page moves from `draft` to `grounded`, or you get a list of what is wrong with it.                       |
| 4. Check    | The gaps in your explanation. Log each doubt with `/es-iwrong <topic>`.                                      |
| 5. Decide   | The checks you must pass before moving on, and what you can safely postpone.                                 |

## Rules that keep it honest

1. **Sources go in `raw/` as text.** The agent cannot read PDFs. Convert them to markdown first, for example with Marker, Nougat or Mathpix. Storing PDFs or scans in `raw/` anyway? Run `git lfs install` once first.
2. **Practice before you read more.** Two ingests in a row with no practice between them means you are collecting, not learning. The kit flags it.
3. **Trust only `grounded` pages.** A `draft` page has not yet survived `/es-falsify` and `/es-audit`.
4. **If it is not in a file, it does not exist.** Anything said only in chat is lost. Have the agent write it down, then commit it.

## Coming back later

| When                 | Run                                                                    |
| -------------------- | ---------------------------------------------------------------------- |
| Starting a session   | `/es-continue` picks up where the last session ended.                  |
| Not sure what to do  | `/es-next` names one action. `/es-buddy` tells you which command fits. |
| After a real session | `/es-state` rewrites `STATE.md`, a one-page snapshot of where you are. |
| Once a week          | `/es-stats` shows whether you are practicing or only reading.          |

## Where things live

```text
raw/        your sources (the agent reads them, never edits them)
wiki/       pages the agent builds from your sources
notes/      your goals, doubts and decisions
problems/   your solutions
STATE.md    where you are right now; read this first
```

## Go deeper

- [docs/guide.md](docs/guide.md): the full guide. Why the kit exists, source tiers, commit types, troubleshooting.
- [docs/command-catalog.md](docs/command-catalog.md): all 73 commands, grouped.
- [AGENTS.md](AGENTS.md): the rules the agent follows.

## License

[MIT](LICENSE).
