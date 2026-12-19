---
description: "Set up Ultron in the current project: creates ultron/ (Guardian policy, memory, workflows, evals, approval queue, engine). Run once per project before /ultron. Safe to re-run; it never overwrites."
argument-hint: "[--upgrade to refresh the engine after a plugin update]"
---

Set up Ultron in this project. Work from the project root.

1. Run the engine's init. It creates only the files that are missing and never overwrites one that exists:

   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ultron.py" init $ARGUMENTS
   ```

   If that path does not resolve, find the engine with `find ~/.claude/plugins -path '*ultron*/scripts/ultron.py' | head -1` and run that file with `init`.

2. Run `python3 ultron/bin/ultron.py eval -v` and report the pass count. If anything fails, show the failing lines and stop.

3. Tell the human, briefly:
   - what was created, and what was kept because it already existed
   - that the Guardian hook now gates tool calls in this project: Tier 2 actions (send, post, schedule, deploy, writes to accounting, calendar and other systems of record) raise a permission prompt, and Tier 3 actions (live orders, moving money, force-push, hard reset, secrets files) are blocked
   - that `ultron/memory/profile.md` should be filled in first, because every agent reads it
   - that `/ultron <objective>` is the entry point, and `/ultron-halt` stops everything

4. Offer, in one line, to interview them for the profile now (businesses, 90-day goals, tools, voice, standing rules). If they say yes, ask one short question at a time and write their answers into `ultron/memory/profile.md`.

Do not create or change `.claude/settings.json`.
