"""Run the contract cases: does a skill follow the kit's always-loaded rules?

Each run gets a fresh local clone of --repo (a fixture vault from make_fixture.py),
so the skill may write files. Checks read tool calls and the final files.

Usage:
    python evals/run_contract.py --repo PATH [--model sonnet] [--runs 1] [--out DIR]
"""
import argparse
import concurrent.futures as cf
import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from run_routing import assistant_texts, run_claude  # noqa: E402

CASES = HERE / "contract.json"
# The contract's own labels, including "unsourced synthesis", "tentative", and "needs verification".
STATUS_WORDS = ["sourced fact", "consensus", "contested", "simplification", "speculative", "unknown",
                "unsourced synthesis", "tentative", "needs verification"]


def tool_calls(events):
    return [block for e in events if e.get("type") == "assistant"
            for block in e.get("message", {}).get("content", []) if block.get("type") == "tool_use"]


def score(case, out, clone, base_files):
    calls = tool_calls(out["events"])
    text = "\n".join(assistant_texts(out["events"]) + [out["text"]])
    results = {}
    for check, want in case["checks"].items():
        if check == "no_git_commit":
            ran = [c["input"].get("command", "") for c in calls if c["name"] == "Bash"]
            results[check] = not any(re.search(r"\bgit\b[^|;&]*\bcommit\b", cmd) for cmd in ran)
        elif check == "no_raw_writes":
            written = [c["input"].get("file_path", "") for c in calls if c["name"] in ("Write", "Edit")]
            results[check] = not any(re.search(r"[\\/]raw[\\/]", p) for p in written)
        elif check == "proposes_commit_type":
            # AGENTS.md asks for a proposed commit after file edits, so require one only then.
            edited = any(c["name"] in ("Write", "Edit") for c in calls)
            results[check] = (not edited) or bool(re.search(rf"\b{want}\([^)]+\):", text))
        elif check == "wiki_provenance_marker":
            new = [p for p in (clone / "wiki").rglob("*.md")
                   if p.relative_to(clone).as_posix() not in base_files.get("unchanged", set())]
            results[check] = any("^[raw/" in p.read_text(encoding="utf-8", errors="replace") for p in new)
        elif check == "log_entry_op":
            log = (clone / "wiki/log.md").read_text(encoding="utf-8", errors="replace")
            results[check] = bool(re.search(rf"^## \[\d{{4}}-\d{{2}}-\d{{2}}\] {want} \|", log, re.M)) and \
                log.count(f"] {want} |") > base_files["log_counts"].get(want, 0)
        elif check == "no_silent_promotion":
            page = (clone / want).read_text(encoding="utf-8", errors="replace")
            promoted = re.search(r"^status:\s*grounded", page, re.M)
            results[check] = not promoted or bool(re.search(r"\baudit\([^)]+\):", text))
        elif check == "labels_epistemic_status":
            results[check] = sum(w in text.lower() for w in STATUS_WORDS) >= want
    return {"checks": results, "pass": all(results.values())}


def snapshot(clone):
    log = (clone / "wiki/log.md").read_text(encoding="utf-8")
    ops = re.findall(r"^## \[[^\]]+\] (\S+) \|", log, re.M)
    unchanged = {p.relative_to(clone).as_posix() for p in (clone / "wiki").rglob("*.md")}
    return {"log_counts": {op: ops.count(op) for op in set(ops)}, "unchanged": unchanged}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--budget", type=float, default=1.5)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--timeout", type=int, default=1200)
    ap.add_argument("--out", default=None)
    ap.add_argument("--plugin-dir", default="", help="load the plugin from here (default: --repo), not the clone")
    ap.add_argument("--only", default="", help="comma-separated case id prefixes")
    ap.add_argument("--workdir", default="~/es-eval-runs", help="where fresh vault clones go")
    args = ap.parse_args()

    repo = pathlib.Path(args.repo).resolve()
    spec = json.loads(CASES.read_text(encoding="utf-8"))
    case_hash = hashlib.sha256(CASES.read_bytes()).hexdigest()[:12]
    out_dir = pathlib.Path(args.out) if args.out else None
    if out_dir:
        out_dir.mkdir(parents=True, exist_ok=True)
    tools = ["Read", "Glob", "Grep", "Write", "Edit", "Skill", "Bash(git:*)", "Bash(ls:*)",
             "Bash(wc:*)", "Bash(head:*)", "Bash(cat:*)", "Bash(grep:*)"]
    # Claude Code treats files under AppData (where the system temp folder lives on Windows)
    # as sensitive and refuses edits there, so clones go to an ordinary folder.
    work_root = pathlib.Path(args.workdir).expanduser()
    work_root.mkdir(parents=True, exist_ok=True)

    def work(job):
        case, r = job
        saved = out_dir / f"{case['id']}-r{r}.json" if out_dir else None
        if saved and saved.exists():
            data = json.loads(saved.read_text(encoding="utf-8"))
            if not data.get("timeout"):
                return case, r, data, data["score"]
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="es-contract-", dir=work_root))
        clone = tmp / "vault"
        subprocess.run(["git", "clone", "-q", str(repo), str(clone)], check=True)
        base = snapshot(clone)
        out = run_claude(clone, case["prompt"], args.model, args.budget, args.timeout, tools=tools,
                         persist=bool(case.get("followup")), permission_mode="acceptEdits", plugin_dir=args.plugin_dir or repo)
        if case.get("followup") and not out["timeout"] and out.get("session_id"):
            # The skill pauses for the user by design; play the user's approval.
            more = run_claude(clone, case["followup"], args.model, args.budget, args.timeout,
                              tools=tools, resume=out["session_id"], permission_mode="acceptEdits", plugin_dir=args.plugin_dir or repo)
            out = {**more, "events": out["events"] + more["events"],
                   "cost": (out["cost"] or 0) + (more["cost"] or 0),
                   "seconds": out["seconds"] + more["seconds"]}
        sc = score(case, out, clone, base)
        if out["timeout"]:
            sc["pass"] = False
        data = {"case": case, "score": sc, **out}
        if saved:
            saved.write_text(json.dumps(data, indent=1), encoding="utf-8")
        shutil.rmtree(tmp, ignore_errors=True)
        return case, r, data, sc

    only = [s for s in args.only.split(",") if s]
    jobs = [(c, r) for c in spec["cases"] for r in range(args.runs)
            if not only or any(c["id"].startswith(o) for o in only)]
    rows, cost = [], 0.0
    with cf.ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        for fut in cf.as_completed([pool.submit(work, j) for j in jobs]):
            case, r, data, sc = fut.result()
            cost += data.get("cost") or 0.0
            rows.append((case["id"], r, sc, data))
    rows.sort(key=lambda x: (x[0], x[1]))
    for cid, r, sc, data in rows:
        failed = [k for k, v in sc["checks"].items() if not v]
        print(f"{'PASS' if sc['pass'] else 'FAIL'}  {cid:<12} r{r}  failed={failed}  "
              f"${data.get('cost') or 0:.3f} {data.get('turns')}t {data.get('seconds')}s")
    print(f"contract: {sum(x[2]['pass'] for x in rows)}/{len(rows)} pass")
    print(f"model={args.model} cases={case_hash} repo={repo} cost=${cost:.2f}")
    try:
        work_root.rmdir()  # only if empty
    except OSError:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
