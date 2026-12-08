#!/usr/bin/env python3
"""Index every installed Claude skill and rank them against a prompt.

Reads only the YAML frontmatter (name + description) of each SKILL.md, so it
is fast even with thousands of skills. Standard library only.

Usage:
  match_skills.py "build me a landing page"        # top matches, markdown
  match_skills.py "..." --top 20 --json            # machine-readable
  match_skills.py --list                           # compact catalog of everything
  match_skills.py --sources                        # where skills were found
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from collections import Counter
from pathlib import Path

STOP = set("""a an the and or but if then of to in on for with at by from as is are was were be been
this that these those it its i me my we our you your can could should would will just
please want need make build create use using get do does did how what when where which who
about into out up down over any some all more most also not no so than too very""".split())

# Folders that hold copies of skills for other tools, or tests; never the live ones.
SKIP_DIRS = {".agents", ".codex", ".opencode", ".cursor", ".gemini", "node_modules",
             ".git", "tests", "test", "__pycache__", "examples", "evals"}


def home() -> Path:
    return Path(os.path.expanduser("~"))


def parse_frontmatter(text: str) -> dict:
    """Tolerant frontmatter reader (name/description, incl. folded > and | blocks)."""
    m = re.match(r"^﻿?---\s*\r?\n(.*?)\r?\n---\s*(?:\r?\n|$)", text, re.S)
    if not m:
        return {}
    out: dict = {}
    key = None
    block: list[str] = []
    style = None

    def flush():
        nonlocal key, block, style
        if key is not None:
            joined = ("\n" if style == "|" else " ").join(s.strip() for s in block).strip()
            out[key] = joined.strip("\"'")
        key, block, style = None, [], None

    for line in m.group(1).splitlines():
        top = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if top and not line.startswith((" ", "\t")):
            flush()
            key, val = top.group(1), top.group(2).strip()
            if val in (">", "|", ">-", "|-", ">+", "|+"):
                style = val[0]
            elif val:
                block = [val]
        elif key is not None:
            block.append(line)
    flush()
    return out


def read_skill(path: Path, source: str) -> dict | None:
    try:
        head = path.read_text(encoding="utf-8", errors="replace")[:6000]
    except OSError:
        return None
    fm = parse_frontmatter(head)
    name = fm.get("name") or path.parent.name
    desc = fm.get("description", "").strip()
    if not desc:
        # Fall back to the first prose line so skills without a description still show up.
        body = re.sub(r"^---.*?---", "", head, count=1, flags=re.S)
        for ln in body.splitlines():
            ln = ln.strip().lstrip("#").strip()
            if ln:
                desc = ln
                break
    return {"name": name, "description": desc, "source": source, "path": str(path)}


def walk_skills(root: Path, source: str, max_depth: int = 4):
    """Yield (SKILL.md, source) under root, skipping tool-copy and test folders."""
    root = Path(root)
    if not root.is_dir():
        return
    base = len(root.parts)
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        if len(Path(dirpath).parts) - base > max_depth:
            dirnames[:] = []
            continue
        if "SKILL.md" in filenames:
            yield Path(dirpath) / "SKILL.md", source


def discover(extra: list[str], cwd: Path) -> list[dict]:
    found: list[tuple[Path, str]] = []

    # 1. Personal skills.
    found += walk_skills(home() / ".claude" / "skills", "personal")
    # 2. Project skills.
    found += walk_skills(cwd / ".claude" / "skills", "project")

    # 3. Installed plugins. Trust installed_plugins.json so stale cached versions are ignored.
    reg = home() / ".claude" / "plugins" / "installed_plugins.json"
    try:
        plugins = json.loads(reg.read_text(encoding="utf-8")).get("plugins", {})
    except (OSError, ValueError):
        plugins = {}
    for key, installs in plugins.items():
        plugin = key.split("@")[0]
        for inst in installs if isinstance(installs, list) else [installs]:
            ip = Path(inst.get("installPath", ""))
            found += walk_skills(ip / "skills", f"plugin:{plugin}")

    # 4. Skills bundled with the Claude desktop app (Anthropic skills).
    desk_roots = []
    appdata = os.environ.get("LOCALAPPDATA")
    if appdata:
        desk_roots.append(Path(appdata) / "Claude-Data")
    desk_roots += [home() / "Library" / "Application Support" / "Claude",
                   home() / ".config" / "Claude"]
    for r in desk_roots:
        if r.is_dir():
            for sp in r.glob("**/skills-plugin/*/*/skills"):
                found += walk_skills(sp, "anthropic")

    # 5. Anything the user points at.
    for e in extra:
        found += walk_skills(Path(e).expanduser(), "extra")

    skills, seen = [], set()
    for path, source in found:
        s = read_skill(path, source)
        if not s:
            continue
        ident = (source, s["name"].lower())
        if ident in seen:
            continue
        seen.add(ident)
        skills.append(s)
    return skills


def tokens(text: str) -> list[str]:
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if w in STOP or len(w) < 2:
            continue
        # Light stemming so "dashboards" matches "dashboard" and "testing" matches "test".
        for suf in ("ing", "ies", "es", "s", "ed"):
            if w.endswith(suf) and len(w) - len(suf) >= 3:
                w = w[: -len(suf)] + ("y" if suf == "ies" else "")
                break
        out.append(w)
    return out


def rank(skills: list[dict], prompt: str, k1: float = 1.4, b: float = 0.6) -> list[dict]:
    q = tokens(prompt)
    if not q:
        return []
    docs = []
    for s in skills:
        name_t = tokens(s["name"].replace("-", " ").replace(":", " "))
        desc_t = tokens(s["description"])
        docs.append((name_t * 3) + desc_t)  # name hits count triple
    n = len(docs)
    avg = sum(len(d) for d in docs) / max(n, 1)
    df = Counter()
    for d in docs:
        df.update(set(d))
    qset = set(q)
    results = []
    for s, d in zip(skills, docs):
        tf = Counter(d)
        score, hits = 0.0, []
        for t in qset:
            if t in tf:
                idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
                f = tf[t]
                score += idf * f * (k1 + 1) / (f + k1 * (1 - b + b * len(d) / avg))
                hits.append(t)
        if score > 0:
            results.append({**s, "score": round(score, 2), "matched": sorted(hits)})
    results.sort(key=lambda r: -r["score"])
    return results


def clip(text: str, n: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("prompt", nargs="*", help="the prompt to match skills against")
    ap.add_argument("--top", type=int, default=12)
    ap.add_argument("--desc-chars", type=int, default=300, help="description length in output")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--list", action="store_true", help="print every skill (name + short description)")
    ap.add_argument("--sources", action="store_true", help="count skills per source")
    ap.add_argument("--extra-dir", action="append", default=[], help="additional folder of skills")
    args = ap.parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    skills = discover(args.extra_dir, Path.cwd())

    if args.sources:
        for src, c in Counter(s["source"] for s in skills).most_common():
            print(f"{c:4d}  {src}")
        print(f"{len(skills):4d}  total")
        return 0

    if args.list:
        if args.json:
            print(json.dumps(skills, indent=2))
        else:
            for s in sorted(skills, key=lambda s: (s["source"], s["name"])):
                print(f"- {s['name']} [{s['source']}]: {clip(s['description'], args.desc_chars)}")
        return 0

    prompt = " ".join(args.prompt).strip()
    if not prompt:
        ap.error("give a prompt, or use --list / --sources")
    ranked = rank(skills, prompt)[: args.top]
    if args.json:
        print(json.dumps({"prompt": prompt, "skills_scanned": len(skills), "matches": ranked}, indent=2))
        return 0
    print(f"Scanned {len(skills)} installed skills. Top {len(ranked)} lexical matches:\n")
    if not ranked:
        print("No keyword overlap. Fall back to --list and judge by description.")
    for i, r in enumerate(ranked, 1):
        print(f"{i}. {r['name']}  [{r['source']}]  score {r['score']}  matched: {', '.join(r['matched'])}")
        print(f"   {clip(r['description'], args.desc_chars)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
