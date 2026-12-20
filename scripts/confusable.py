"""List the skill pairs whose names and descriptions overlap most.

Routing errors concentrate on confusable siblings, so the top pairs are the first
candidates to sharpen, merge, or route through a parent skill. Standard library only.

Usage: python scripts/confusable.py [--top 15]
"""
import math
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STOP = set("a an the of for to and or in on with by from as is be it its that this into over across "
           "user users current any one each per".split())


def tokens(text):
    words = re.findall(r"[a-z]+", text.lower())
    return [w[:-1] if w.endswith("s") and len(w) > 4 else w for w in words if w not in STOP and len(w) > 2]


def main():
    top = int(sys.argv[sys.argv.index("--top") + 1]) if "--top" in sys.argv else 15
    docs = {}
    for skill in sorted((ROOT / "skills").glob("*/SKILL.md")):
        text = skill.read_text(encoding="utf-8")
        desc = re.search(r"^description:\s*(.*)$", text, re.M).group(1)
        name = skill.parent.name
        docs[name] = tokens(name.replace("es-", "").replace("-", " ") + " " + desc)
    df = Counter(w for toks in docs.values() for w in set(toks))
    n = len(docs)
    vec = {}
    for name, toks in docs.items():
        tf = Counter(toks)
        v = {w: c * math.log((n + 1) / (df[w] + 0.5)) for w, c in tf.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        vec[name] = {w: x / norm for w, x in v.items()}
    names = sorted(vec)
    pairs = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            sim = sum(x * vec[b].get(w, 0.0) for w, x in vec[a].items())
            pairs.append((sim, a, b))
    pairs.sort(reverse=True)
    print("similarity  pair")
    for sim, a, b in pairs[:top]:
        print(f"{sim:9.2f}   {a}  ~  {b}")


if __name__ == "__main__":
    main()
