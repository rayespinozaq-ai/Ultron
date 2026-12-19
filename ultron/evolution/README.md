# Evolution

`proposals/YYYY-MM-DD-<slug>.md` holds upgrade proposals written by the `evolver`. Each one has: Status (proposed, applied, rejected), Problem, Evidence, Change (exact diff), Test, Risk and rollback.

Nothing here is applied until the human approves it in `/ultron-evolve`. Proposals can never change `ultron/guardian/`, `ultron/bin/`, the plugin's hooks or `.claude/settings.json`.
