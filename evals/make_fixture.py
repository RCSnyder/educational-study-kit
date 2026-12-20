"""Turn a scratch checkout into a mid-study vault for the routing evals.

The vault gets one pinned goal, a raw source, two wiki pages (one grounded, one draft),
log entries, and typed commits, so cases that assume earlier sessions ("where was I?")
test routing rather than the empty-vault path. Run it only on a scratch copy: it commits.

Usage: python evals/make_fixture.py PATH
"""
import pathlib
import subprocess
import sys

FILES = {
    "notes/ml-foundations-for-my-thesis-query.md": """---
type: canonical-query
status: active
opened: 2026-12-01
---

# Canonical query

> I need enough machine-learning foundations (backpropagation, normalization, attention, and the probability behind them) to read and critique the training-dynamics papers in my thesis area.

## What done looks like

- I can derive backpropagation for a two-layer network unaided.
- I can explain what batch normalization does and what is still disputed about why it works.

## Out of scope

- Reinforcement learning.
- Hardware and systems work.
""",
    "raw/attention-is-all-you-need.md": "# Attention Is All You Need (markdown conversion)\n\nAbstract: The dominant sequence transduction models are based on recurrent or convolutional networks...\n",
    "wiki/concept/batch-normalization.md": """---
type: concept
tier: 1
confidence: medium
status: grounded
updated: 2026-12-05
suggested-by:
  - notes/ml-foundations-for-my-thesis-query.md
---

# Batch normalization

> Normalizes each layer's inputs over the mini-batch to stabilize and speed up training.

## Core claim

Batch normalization reduces internal covariate shift. ^[raw/ioffe-szegedy-2015.md:abstract]
""",
    "wiki/concept/central-limit-theorem.md": """---
type: concept
tier: 3
confidence: medium
status: draft
updated: 2026-12-08
suggested-by:
  - notes/ml-foundations-for-my-thesis-query.md
---

# Central limit theorem

> Sums of many independent finite-variance variables are approximately normal.
""",
}

LOG = """
## [2026-12-01] goal | ml-foundations-for-my-thesis
## [2026-12-04] ingest | ioffe-szegedy-2015
## [2026-12-05] promote | batch-normalization
## [2026-12-08] ingest | central-limit-theorem lecture notes
"""

COMMITS = [
    (["notes/ml-foundations-for-my-thesis-query.md"], "goal(ml-foundations): pin thesis foundations goal"),
    (["wiki/concept/batch-normalization.md"], "ingest(batch-normalization): add concept page from ioffe-szegedy-2015"),
    (["wiki/concept/central-limit-theorem.md"], "ingest(central-limit-theorem): add draft page from lecture notes"),
    (["raw/attention-is-all-you-need.md", "wiki/log.md"], "raw(attention): add attention paper markdown"),
]


def main(path):
    root = pathlib.Path(path)
    for rel, text in FILES.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8", newline="\n")
    with open(root / "wiki/log.md", "a", encoding="utf-8", newline="\n") as f:
        f.write(LOG)
    git = ["git", "-c", "user.name=eval", "-c", "user.email=eval@example.invalid", "-C", str(root)]
    for paths, message in COMMITS:
        subprocess.run(git + ["add", *paths], check=True)
        subprocess.run(git + ["commit", "-q", "-m", message], check=True)


if __name__ == "__main__":
    main(sys.argv[1])
