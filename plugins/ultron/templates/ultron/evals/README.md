# Evals

The safe environment the improvement loop tests in.

- `policy_cases.jsonl`: one tool call per line with the decision the Guardian must give (`pass`, `ask` or `deny`). Add a line whenever you connect a new app or change `policy.json`.
- `scenarios.md`: sample objectives with what a good result looks like. `/ultron-eval` runs one in a git worktree and has the Critic score it, so a prompt change can be compared before and after.

Run the deterministic part any time: `python3 ultron/bin/ultron.py eval -v`
