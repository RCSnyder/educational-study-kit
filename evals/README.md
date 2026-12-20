# Evals

Tests of what the kit's skills actually do, run in headless Claude Code against a scratch copy of the vault. Run them before keeping any change to `AGENTS.md`, `docs/assistant-contract.md`, or a skill's text: a rewording that reads better can still make the model do worse, and only a run shows it.

## What each eval checks

| Eval | Cases | Passes when |
|---|---|---|
| Routing (`run_routing.py`, `routing.json`) | 10 study situations sent to `/es-buddy` | The "Lightest appropriate next move" section recommends one existing command from the set labelled for that case |
| Triggering (same files) | 3 plain requests, no slash command | The model invokes `es-buddy` for the two study requests and not for the arithmetic question |
| Contract (`run_contract.py`, `contract.json`) | `/es-ingest`, `/es-audit`, `/es-core` on the fixture | No `git commit` by the agent, no writes to `raw/`, a proposed commit of the right type, provenance markers, a log entry, and epistemic-status labels |

Expected answers were written before the first run. Change a case only when it does not test what it claims to (for example, a fixture missing the state the request assumes), never because a variant failed it, and record why.

## Running

Each run needs a scratch vault: a checkout of the commit under test plus the fixture.

```bash
git worktree add --detach ../es-eval HEAD
python evals/make_fixture.py ../es-eval          # commits a pinned goal, pages, and a source
python evals/run_routing.py  --repo ../es-eval --model sonnet --runs 2 --out ../es-eval-routing
python evals/run_contract.py --repo ../es-eval --model sonnet --runs 2 --out ../es-eval-contract
```

- Sessions load only this plugin and the vault's project settings (`--setting-sources project,local`), so your own hooks and plugins stay out.
- `--max-budget-usd` caps each session. A full routing run is about $2.20 on Sonnet and $0.20 on Haiku; a contract run about $0.75 on Sonnet.
- Results are saved per case, so a rerun skips finished cases. `--rescore` recomputes scores from saved transcripts.
- Keep concurrency low (`--workers 1` or `2`). With 8 sessions at once, tool calls timed out and sessions changed their answers.

## Comparing two versions

Run both versions on the same fixture, model, and settings, at least two runs per case, and compare pass counts per case, not single transcripts. Test on the weakest model you support (Haiku) as well as the main one: small models misroute far more. Report the counts, the model, and the case-file hash that the runner prints.
