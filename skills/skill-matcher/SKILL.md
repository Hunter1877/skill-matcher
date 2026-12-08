---
name: skill-matcher
description: Finds which of the user's installed Claude skills best fit a task or prompt by reading every skill's name and description. Use this whenever the user asks "which skill should I use", "is there a skill for this", "what skills do I have for X", "match skills to this prompt", "recommend a skill", or pastes a task and wonders what tooling could help, even if they never say "skill-matcher". Also use it proactively before a large or unfamiliar task when the user has many skills installed and you are unsure which apply.
---

# Skill Matcher

People accumulate hundreds of skills across plugins, and nobody remembers what each one does. This skill reads the name and description of every installed skill and recommends the few that fit a given prompt, so the right one gets used instead of forgotten.

## How to run it

1. Take the prompt or task the user wants matched. If they only described a goal vaguely, use their wording as-is; do not invent details.
2. Run the indexer. It finds personal skills (`~/.claude/skills`), project skills (`.claude/skills`), installed plugin skills, and Claude desktop's bundled skills, and ignores stale cached plugin versions:

   ```bash
   python -I "<this skill's folder>/scripts/match_skills.py" "<the prompt>" --top 15
   ```

   On Windows use `python` or `py`. The path is wherever this skill was installed, for example `~/.claude/skills/skill-matcher/scripts/match_skills.py`.
3. Read the candidates yourself and decide. The script is a keyword pre-filter (BM25 over name plus description, names weighted higher). It cannot tell that "pull request review" wants a code-review skill rather than every skill that mentions "review", and it misses synonyms. Your judgment is the real matcher; the script just narrows 300+ skills to a readable shortlist.
4. If the shortlist looks weak or off-topic, widen the net: run `--list` to see the whole catalog (one line per skill) and scan it for skills the keywords missed. Try `--top 30` or rephrase the query with synonyms (for example "UI" and "interface", "test" and "verify") before concluding nothing fits.
5. Use `--sources` if the user asks what was scanned, and `--extra-dir <path>` to include a folder of skills outside the standard locations.

## What to answer with

Give a short ranked list, best first, usually 1 to 5 skills. For each:

- **Name** and where it comes from (personal, plugin name, anthropic)
- **Why it fits**, one sentence tied to the user's actual prompt, drawn from the skill's description
- **How to invoke it**: `/name` (or `/plugin:name`), or say you can load it for them

Then add one line on skills that looked relevant but are not (for example, a keyword match for a different language or stack), only when that is likely to confuse. If nothing fits, say so plainly and suggest doing the task directly; do not stretch a weak match into a recommendation.

When two skills overlap (for example a general builder and a specialised reviewer), say which to start with and which to follow up with, rather than listing both as equals.

## Notes

- Only name and description are read, never the full skill bodies, so results depend on how well each description is written. A skill with a vague description will be under-ranked; mention this if a skill the user expected is missing.
- Plugin skills only count if the plugin is installed per `~/.claude/plugins/installed_plugins.json`.
- Nothing is modified or uploaded. Everything runs locally.
