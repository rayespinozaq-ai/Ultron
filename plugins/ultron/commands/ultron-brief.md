---
description: "Ultron daily brief: market regime and setups, yesterday's business numbers, pipeline and follow-ups, today's content, and what is waiting for approval. Read-only apart from drafts; safe to run on a schedule."
---

Run the workflow in `ultron/workflows/daily-brief.md` as Ultron (the same rules as `/ultron`).

- Steps 1–4 go out in parallel, one agent each. Tell each agent to skip, in one line, any part whose data source is not connected.
- This command never performs a Tier 2 action. Outbound drafts go to `ultron/drafts/` and the approval queue.
- Have `critic` check the combined brief, then `memory-keeper` record the run (slug `daily-brief`).
- Output one screen: numbers first with their as-of dates, then the approval queue from `python3 ultron/bin/ultron.py queue list`, then at most 3 things worth the human's attention today.

To run this every morning, the human can ask Claude Code to schedule `/ultron-brief`. A scheduled run cannot answer permission prompts, so it can only read, draft and queue.
