"""Check the kit's manifests, skills, links, and generated content.

Usage:
    python scripts/validate.py          # check only; exits 1 on any failure (CI runs this)
    python scripts/validate.py --fix    # regenerate derived content first, then check

Derived content (never edit by hand):
    manifest.json  canonical_commands   sorted skill names
    skills/es-buddy/references/catalog.md   every skill's name and description, by category

Standard library only, so it runs anywhere Python 3.10+ does.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / "skills"
ROUTER = "es-buddy"
CATALOG = SKILLS / ROUTER / "references" / "catalog.md"
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
PLUGIN_FIELDS = {"$schema", "name", "version", "description", "author", "homepage",
                 "repository", "license", "keywords", "extensions"}
SCHEMA = "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
# Old product names and Copilot-only paths that must not come back. This file and the
# practices doc that records the migration are allowed to mention them.
STALE = re.compile(r"GHCP|\.github/prompts|copilot-instructions\.md|\.prompt\.md")
STALE_OK = {"scripts/validate.py", "docs/skill-kit-practices.md"}
LINK_RE = re.compile(r"\]\(([^)\s]+)\)")

errors: list[str] = []


def check(cond: bool, msg: str) -> None:
    if not cond:
        errors.append(msg)


def rel(p: Path) -> str:
    return p.relative_to(ROOT).as_posix()


def load_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        errors.append(f"{rel(path)}: cannot read JSON ({e})")
        return {}


def frontmatter(path: Path) -> tuple[dict, str] | None:
    """Parse flat `key: value` frontmatter. The kit keeps frontmatter flat so this suffices."""
    text = path.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not m:
        return None
    fields = {}
    for line in m.group(1).splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, sep, value = line.partition(":")
        if not sep or line.startswith(" "):
            errors.append(f"{rel(path)}: frontmatter must be flat `key: value` lines, got {line!r}")
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1].replace("''", "'") if value[0] == "'" else json.loads(value)
        fields[key.strip()] = value
    return fields, text[m.end():]


# --- manifests ----------------------------------------------------------------------------

def check_manifests() -> None:
    root = load_json(ROOT / "plugin.json")
    claude = load_json(ROOT / ".claude-plugin/plugin.json")
    market = load_json(ROOT / ".claude-plugin/marketplace.json")
    settings = load_json(ROOT / ".claude/settings.json")

    check(root.get("$schema") == SCHEMA, f"plugin.json: $schema must be {SCHEMA}")
    extra = set(root) - PLUGIN_FIELDS
    check(not extra, f"plugin.json: fields not allowed by Agent Plugins 1.0: {sorted(extra)}")
    entries = market.get("plugins", [])
    check(len(entries) == 1, ".claude-plugin/marketplace.json: expected exactly one plugin entry")
    entry = entries[0] if entries else {}
    for field in ("name", "version", "description"):
        values = {root.get(field), claude.get(field), entry.get(field)}
        check(len(values) == 1, f"manifests disagree on {field}: {values}")
    check(market.get("metadata", {}).get("version") == root.get("version"),
          "marketplace.json metadata.version must equal plugin version")
    check(entry.get("source") == "./", "marketplace.json: plugin source must be ./")
    name, mname = root.get("name"), market.get("name")
    check(mname in settings.get("extraKnownMarketplaces", {}),
          f".claude/settings.json: extraKnownMarketplaces must be keyed by marketplace name {mname!r}")
    check(settings.get("enabledPlugins", {}).get(f"{name}@{mname}") is True,
          f".claude/settings.json: enabledPlugins must enable {name}@{mname}")


# --- skills -------------------------------------------------------------------------------

def check_skills() -> list[dict]:
    skills = []
    for d in sorted(p for p in SKILLS.iterdir() if p.is_dir()):
        path = d / "SKILL.md"
        if not path.exists():
            errors.append(f"{rel(d)}: missing SKILL.md")
            continue
        parsed = frontmatter(path)
        if parsed is None:
            errors.append(f"{rel(path)}: missing frontmatter")
            continue
        fm, body = parsed
        name, desc = fm.get("name", ""), fm.get("description", "")
        check(name == d.name, f"{rel(path)}: name {name!r} must equal folder {d.name!r}")
        check(bool(NAME_RE.match(name)) and len(name) <= 64, f"{rel(path)}: invalid name {name!r}")
        check(0 < len(desc) <= 1024, f"{rel(path)}: description must be 1-1024 characters")
        check(body.count("\n") < 500, f"{rel(path)}: body must stay under 500 lines")
        explicit = fm.get("disable-model-invocation") == "true"
        codex = d / "agents" / "openai.yaml"
        codex_explicit = codex.exists() and re.search(
            r"^\s*allow_implicit_invocation:\s*false\s*$", codex.read_text(encoding="utf-8"), re.M)
        check(explicit == bool(codex_explicit),
              f"{rel(path)}: disable-model-invocation and agents/openai.yaml policy must agree")
        if not explicit:
            # A model-invocable skill is chosen from its description alone.
            check("Use when" in desc and "Not for" in desc,
                  f"{rel(path)}: model-invocable skill needs 'Use when' and 'Not for' in its description")
        skills.append({"name": name, "description": desc, "explicit": explicit})
    check(any(s["name"] == ROUTER and not s["explicit"] for s in skills),
          f"{ROUTER} must exist and be model-invocable")
    return skills


# --- derived content ----------------------------------------------------------------------

def catalog_text(skills: list[dict]) -> str:
    """Router catalog, grouped by the categories in docs/command-catalog.md."""
    categories: dict[str, str] = {}
    for line in (ROOT / "docs/command-catalog.md").read_text(encoding="utf-8").splitlines():
        m = re.match(r"\|\s*([^|`]+?)\s*\|\s*`/(es-[a-z0-9-]+)`", line)
        if m:
            categories.setdefault(m.group(2), m.group(1))
    order: list[str] = list(dict.fromkeys(categories.values()))
    groups: dict[str, list[dict]] = {}
    for s in skills:
        if s["name"] == ROUTER:
            continue
        cat = categories.get(s["name"], "Other")
        if cat not in order:
            order.append(cat)
        groups.setdefault(cat, []).append(s)
    lines = [
        "# Command catalog",
        "",
        "<!-- Generated by scripts/validate.py --fix from each skill's frontmatter. Do not edit. -->",
        "",
        "Every command the user can run, by category. Recommend only commands listed here.",
        "",
    ]
    for cat in order:
        if cat not in groups:
            continue
        lines += [f"## {cat}", ""]
        lines += [f"- `/{s['name']}`: {s['description']}" for s in sorted(groups[cat], key=lambda x: x["name"])]
        lines.append("")
    return "\n".join(lines)


def sync_derived(skills: list[dict], fix: bool) -> None:
    names = sorted(s["name"] for s in skills)
    manifest_path = ROOT / "manifest.json"
    manifest = load_json(manifest_path)
    if manifest.get("canonical_commands") != names:
        if fix:
            manifest["canonical_commands"] = names
            manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
                                     encoding="utf-8", newline="\n")
        else:
            errors.append("manifest.json: canonical_commands is out of date (run --fix)")
    want = catalog_text(skills)
    have = CATALOG.read_text(encoding="utf-8") if CATALOG.exists() else None
    if have != want:
        if fix:
            CATALOG.parent.mkdir(parents=True, exist_ok=True)
            CATALOG.write_text(want, encoding="utf-8", newline="\n")
        else:
            errors.append(f"{rel(CATALOG)} is out of date (run --fix)")


# --- links and stale names ----------------------------------------------------------------

def text_files() -> list[Path]:
    files = [ROOT / n for n in ("AGENTS.md", "CLAUDE.md", "README.md", "STATE.md")]
    for folder in ("docs", "skills", "templates", "scripts", "evals"):
        files += [p for p in (ROOT / folder).rglob("*") if p.suffix in {".md", ".py", ".json", ".yaml"}]
    return [p for p in files if p.exists()]


def check_links_and_names() -> None:
    for path in text_files():
        text = path.read_text(encoding="utf-8")
        if rel(path) not in STALE_OK:
            for m in STALE.finditer(text):
                errors.append(f"{rel(path)}: stale reference {m.group(0)!r}")
        if path.suffix != ".md":
            continue
        prose = re.sub(r"```.*?```", "", text, flags=re.S)
        for target in LINK_RE.findall(prose):
            if re.match(r"[a-z]+:", target) or target.startswith("#") or "<" in target or "[" in target:
                continue
            dest = (path.parent / target.split("#")[0]).resolve()
            check(dest.exists(), f"{rel(path)}: broken link {target}")


def main(argv: list[str]) -> int:
    fix = "--fix" in argv
    check_manifests()
    skills = check_skills()
    sync_derived(skills, fix)
    check_links_and_names()
    for e in errors:
        print(f"FAIL {e}")
    print(f"{len(skills)} skills, {len(errors)} problems")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
