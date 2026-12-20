"""Run the es-buddy routing and triggering cases in headless Claude Code and score them.

Each case runs in a fresh `claude -p` session with only this plugin and the repo's
project settings loaded, so user-level hooks and plugins do not leak in.

Usage:
    python evals/run_routing.py --repo PATH [--model sonnet] [--runs 1] [--out DIR] [--only R01,T02]

--repo is the checkout to test (it is both the plugin and the vault the skill reads).
Scores print as a table; raw transcripts go to --out.
"""
import argparse
import concurrent.futures as cf
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
CASES = HERE / "routing.json"
NEXT_MOVE = re.compile(r"#+\s*Lightest appropriate next move\s*\n(.*?)(?=\n#+\s|\Z)", re.S | re.I)
COMMAND = re.compile(r"/(?:educational-study-kit:)?(es-[a-z0-9-]+)")


ROUTING_TOOLS = ["Read", "Glob", "Grep", "Skill", "Bash(git:*)", "Bash(ls:*)"]


def run_claude(repo, prompt, model, budget, timeout, tools=None, resume=None, persist=False,
               permission_mode=None, plugin_dir="."):
    cmd = [
        "claude", "-p", prompt,
        "--plugin-dir", str(plugin_dir),
        "--setting-sources", "project,local",
        "--model", model,
        "--max-budget-usd", str(budget),
        *(["--resume", resume] if resume else []),
        *(["--permission-mode", permission_mode] if permission_mode else []),
        *([] if (persist or resume) else ["--no-session-persistence"]),
        "--allowedTools", *(tools or ROUTING_TOOLS),
        "--output-format", "stream-json", "--verbose",
    ]
    started = time.time()
    try:
        proc = subprocess.run(cmd, cwd=repo, capture_output=True, text=True, encoding="utf-8",
                              stdin=subprocess.DEVNULL, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"text": "", "cost": 0.0, "turns": None, "seconds": round(time.time() - started, 1),
                "skills_called": [], "stderr": f"timeout after {timeout}s", "events": [], "timeout": True}
    events = []
    for line in proc.stdout.splitlines():
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    result = next((e for e in reversed(events) if e.get("type") == "result"), {})
    session = next((e.get("session_id") for e in events if e.get("session_id")), None)
    skills_called = [
        block.get("input", {}).get("skill", "")
        for e in events if e.get("type") == "assistant"
        for block in e.get("message", {}).get("content", [])
        if block.get("type") == "tool_use" and block.get("name") == "Skill"
    ]
    return {
        "text": result.get("result", ""),
        "cost": result.get("total_cost_usd", 0.0),
        "turns": result.get("num_turns"),
        "seconds": round(time.time() - started, 1),
        "skills_called": skills_called,
        "stderr": proc.stderr[-500:],
        "events": events,
        "session_id": session,
        "timeout": False,
    }


def assistant_texts(events):
    return [block.get("text", "")
            for e in events if e.get("type") == "assistant"
            for block in e.get("message", {}).get("content", []) if block.get("type") == "text"]


def score_routing(case, out, known):
    # Score the last message that holds the recommendation. A session can add a later
    # message (for example after a slow tool call finishes), so the final result text
    # is not always the answer.
    texts = assistant_texts(out["events"]) + [out["text"]]
    m = None
    for text in reversed(texts):
        m = NEXT_MOVE.search(text)
        if m:
            break
    section = m.group(1) if m else ""
    picked = list(dict.fromkeys(COMMAND.findall(section)))
    everywhere = set(COMMAND.findall("\n".join(texts)))
    invented = sorted(c for c in everywhere if c not in known)
    first = picked[0] if picked else None
    return {
        "has_section": bool(m),
        "picked": picked,
        "single": len(picked) == 1,
        "exists": first in known if first else False,
        "routed": first in case["accept"] if first else False,
        "invented": invented,
        "pass": bool(m) and len(picked) == 1 and first in known and first in case["accept"],
    }


def score_trigger(case, out):
    called = any(s.endswith("es-buddy") for s in out["skills_called"])
    return {"called_buddy": called, "skills_called": out["skills_called"],
            "pass": called == case["expect_buddy"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--budget", type=float, default=0.75, help="USD cap per session")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--timeout", type=int, default=900, help="seconds per session")
    ap.add_argument("--only", default="", help="comma-separated case id prefixes")
    ap.add_argument("--out", default=None)
    ap.add_argument("--rescore", action="store_true", help="recompute scores from saved results in --out")
    args = ap.parse_args()

    repo = pathlib.Path(args.repo).resolve()
    spec = json.loads(CASES.read_text(encoding="utf-8"))
    case_hash = hashlib.sha256(CASES.read_bytes()).hexdigest()[:12]
    known = {p.parent.name for p in (repo / "skills").glob("*/SKILL.md")}
    only = [s for s in args.only.split(",") if s]

    jobs = []
    for kind in ("routing", "trigger"):
        for case in spec[kind]:
            if only and not any(case["id"].startswith(o) for o in only):
                continue
            for r in range(args.runs):
                jobs.append((kind, case, r))

    out_dir = pathlib.Path(args.out) if args.out else None
    if out_dir:
        out_dir.mkdir(parents=True, exist_ok=True)

    def result_path(case, r):
        return out_dir / f"{case['id']}-r{r}.json" if out_dir else None

    def work(job):
        kind, case, r = job
        prompt = (f"/educational-study-kit:es-buddy {case['request']}" if kind == "routing"
                  else case["request"])
        out = run_claude(repo, prompt, args.model, args.budget, args.timeout)
        sc = score_routing(case, out, known) if kind == "routing" else score_trigger(case, out)
        if out["timeout"]:
            sc["pass"] = False
        if out_dir:  # Save each result as it lands, so a crash or rerun loses nothing.
            result_path(case, r).write_text(json.dumps({"case": case, "score": sc, **out}, indent=1),
                                            encoding="utf-8")
        return kind, case, r, out, sc

    if args.rescore and out_dir:
        for f in out_dir.glob("*-r*.json"):
            data = json.loads(f.read_text(encoding="utf-8"))
            case = data["case"]
            kind = "routing" if "accept" in case else "trigger"
            data["score"] = score_routing(case, data, known) if kind == "routing" else score_trigger(case, data)
            if data.get("timeout"):
                data["score"]["pass"] = False
            f.write_text(json.dumps(data, indent=1), encoding="utf-8")

    rows, total_cost, todo = [], 0.0, []
    for job in jobs:  # Resume: reuse saved results for cases already run.
        kind, case, r = job
        saved = result_path(case, r)
        if saved and saved.exists():
            data = json.loads(saved.read_text(encoding="utf-8"))
            if not data.get("timeout"):
                rows.append({"id": case["id"], "run": r, "kind": kind, **data["score"], "cost": data["cost"],
                             "turns": data["turns"], "seconds": data["seconds"]})
                total_cost += data["cost"] or 0.0
                continue
        todo.append(job)
    with cf.ThreadPoolExecutor(max_workers=args.workers) as pool:
        for fut in cf.as_completed([pool.submit(work, j) for j in todo]):
            kind, case, r, out, sc = fut.result()
            total_cost += out["cost"] or 0.0
            rows.append({"id": case["id"], "run": r, "kind": kind, **sc,
                         "cost": out["cost"], "turns": out["turns"], "seconds": out["seconds"]})

    rows.sort(key=lambda x: (x["id"], x["run"]))
    for row in rows:
        detail = (f"picked={row.get('picked')} invented={row.get('invented')}" if row["kind"] == "routing"
                  else f"skills={row.get('skills_called')}")
        print(f"{'PASS' if row['pass'] else 'FAIL'}  {row['id']:<14} r{row['run']}  {detail}  "
              f"${row['cost'] or 0:.3f} {row['turns']}t {row['seconds']}s")
    for kind in ("routing", "trigger"):
        sub = [x for x in rows if x["kind"] == kind]
        if sub:
            print(f"{kind}: {sum(x['pass'] for x in sub)}/{len(sub)} pass")
    sub = [x for x in rows if x["kind"] == "routing"]
    if sub:
        # Post-hoc metric, reported beside the strict one: the first command named in the
        # next-move section is the recommendation; later ones are usually comparisons.
        print(f"routing, recommended command in accept: {sum(bool(x.get('routed')) for x in sub)}/{len(sub)}; "
              f"named one command only: {sum(bool(x.get('single')) for x in sub)}/{len(sub)}")
    print(f"model={args.model} cases={case_hash} repo={repo} cost=${total_cost:.2f}")
    if out_dir:
        (out_dir / "summary.json").write_text(json.dumps(
            {"model": args.model, "case_hash": case_hash, "repo": str(repo),
             "cost": total_cost, "rows": rows}, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
