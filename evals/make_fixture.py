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
    # Test fixture: a short structured summary written for this eval, not the paper's text.
    # It needs real sections, because a stub source is correctly refused by es-ingest.
    "raw/attention-is-all-you-need.md": """# Attention Is All You Need (Vaswani et al., 2017) - structured notes

Fixture source for the kit's evals: a summary written for testing, not the paper's text.

## 1. Claim

The Transformer replaces recurrence and convolution in sequence transduction with attention alone,
which allows more parallel training.

## 2. Scaled dot-product attention

Attention(Q, K, V) = softmax(Q K^T / sqrt(d_k)) V.
Dividing by sqrt(d_k) keeps the dot products from growing with dimension, which would push the
softmax into regions with very small gradients.

## 3. Multi-head attention

The model runs h = 8 attention heads in parallel on learned projections of Q, K and V, then
concatenates them, so different heads can attend to different positions and representation subspaces.

## 4. Positional encoding

With no recurrence, order is injected by adding sinusoidal positional encodings to the input embeddings.

## 5. Reported results

28.4 BLEU on WMT 2014 English-German and 41.8 BLEU on WMT 2014 English-French, at a fraction of
the training cost of the previous best models.

## 6. Limits stated

Self-attention cost grows quadratically with sequence length; restricting attention to a
neighbourhood is suggested for very long sequences.
""",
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
