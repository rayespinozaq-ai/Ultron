---
description: "Test Ultron in a safe environment: runs the deterministic eval suite (Guardian policy cases, agent lint, memory hygiene) and, if a scenario id is given, runs that sample objective and has the Critic score it."
argument-hint: "[scenario id from ultron/evals/scenarios.md, e.g. S3]"
---

Scenario: $ARGUMENTS

1. Run `python3 ultron/bin/ultron.py eval -v` and report passed/total. List every failure with its detail. A failing gate case means the policy and the hook disagree: stop and tell the human which line.
2. If no scenario was given, stop here.
3. Read the scenario in `ultron/evals/scenarios.md`. Run its objective through the `/ultron` flow with two changes: it performs no Tier 2 action at all, and its outputs go under `ultron/drafts/eval-<id>/`. If git worktrees are available, run it in one so the working tree stays clean.
4. Give `critic` the outputs and the scenario's "Good looks like" list as the acceptance criteria.
5. Record it: `python3 ultron/bin/ultron.py run-log --slug eval-<id> --objective "<scenario objective>" --status <done|partial|failed> --score <critic score> --agents <agents used>`.
6. Report the score and, if earlier `eval-<id>` runs exist in `ultron/memory/runs/index.jsonl`, the change against the last one.
