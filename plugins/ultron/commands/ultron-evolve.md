---
description: "Ultron's self-improvement loop. Audits run metrics and lessons, proposes upgrades with tests, and applies only what you approve."
argument-hint: "[optional focus, e.g. \"sales drafts keep getting REVISE\"]"
---

Run Ultron's improvement loop: Review (Critic) → Upgrade (Evolver) → Protect (Guardian).

Focus: $ARGUMENTS

1. Run `python3 ultron/bin/ultron.py metrics` and `python3 ultron/bin/ultron.py eval`. Note the baseline: runs, average score, weakest agents, eval pass count.
2. Ask `evolver` to audit (narrowed to the focus, if given) and write 1–3 proposals in `ultron/evolution/proposals/`.
3. Ask `critic` to review each proposal: is the evidence real, is this the smallest change that fixes it, is the test meaningful?
4. Ask `guardian` to check each proposal. Any that touches `ultron/guardian/`, `ultron/bin/`, the hooks or `.claude/settings.json`, or that weakens a rule, is rejected.
5. Show the human each surviving proposal in a few lines: problem, evidence, change, test, risk. Ask which to apply.
6. For each approved proposal: have `builder` apply the change, run `ultron.py eval` again (it must still pass in full), run the proposal's test scenario with `/ultron-eval`, and compare with the baseline. If the result is worse, revert the change and say so.
7. For changes that held: add a line to `ultron/CHANGELOG.md` under a new version (minor for a new agent or workflow, patch for a prompt change) and set the proposal's `Status: applied`. For the rest, `Status: rejected` with the reason.
8. Ask `memory-keeper` to record the decisions.

Agent and command files live in the plugin. If this project cannot write to the plugin's folder, put the changed file under `.claude/agents/` or `.claude/commands/` in the project, where it takes precedence, and say that is what was done.

With fewer than 3 recorded runs, say the evidence is thin and propose at most one change.
