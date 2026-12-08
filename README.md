# skill-matcher

A Claude skill that reads the name and description of every skill you have installed and tells you which ones fit a prompt.

If you have a few hundred skills across plugins, you forget what most of them do. Ask Claude "which skill should I use to build a Roblox shop UI?" and it scans your whole library, shortlists candidates, and explains why each one fits.

## How it works

1. `scripts/match_skills.py` finds skills in:
   - `~/.claude/skills` (personal)
   - `.claude/skills` in the current project
   - every plugin listed in `~/.claude/plugins/installed_plugins.json` (stale cached versions are ignored)
   - Claude desktop's bundled skills
   - any folder you pass with `--extra-dir`
2. It reads only each `SKILL.md` frontmatter (name + description) and ranks skills against your prompt with BM25. Name matches count triple.
3. Claude reads the shortlist and makes the final call, because keyword search can't tell "review a pull request" from "anything mentioning review". If the shortlist looks weak, it scans the full catalog.

Standard library Python only. Nothing is uploaded or modified.

## Install

As a plugin:

```
/plugin marketplace add Hunter1877/skill-matcher
/plugin install skill-matcher@skill-matcher
```

Or copy `skills/skill-matcher` into `~/.claude/skills/`.

Then ask things like:

- "Which of my skills would help me write a grant proposal?"
- "Is there a skill for reviewing Python code?"
- "What should I use to turn this screenshot into a UI?"

## Use the script directly

```
python skills/skill-matcher/scripts/match_skills.py "make a roblox shop UI" --top 10
python skills/skill-matcher/scripts/match_skills.py --list       # whole catalog
python skills/skill-matcher/scripts/match_skills.py --sources    # what was scanned
python skills/skill-matcher/scripts/match_skills.py "..." --json
```

## Tests

```
python -m unittest discover tests
```

## Limits

Matching is only as good as each skill's description. A skill with a vague description ranks low, and the keyword pass misses synonyms (Claude's own reading is the safety net).

## License

MIT
