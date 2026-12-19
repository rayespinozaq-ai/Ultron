# Ultron changelog

## v2.0 · 2026-12-19
- Guardian enforced by a hook on every tool call: Tier 3 blocked, Tier 2 asks, with a floor the policy file cannot weaken
- Audit ledger (`ultron/ledger/audit.jsonl`), kill switch (`ultron/guardian/HALT`), daily cap on Tier 2 actions
- Approval queue for unattended runs, cleared with `/ultron-approve`
- Engine `ultron/bin/ultron.py`: ranked memory recall, run index and per-agent metrics, position sizing, paper trading desk, eval suite, dashboard
- All 12 agents return one handoff contract (RESULT · EVIDENCE · CONFIDENCE · NEEDS YOU · OPEN)
- Six department workflows; `/ultron-brief`, `/ultron-approve`, `/ultron-eval`, `/ultron-halt`, `/ultron-dashboard`
- Evolver proposals must pass the eval suite before and after

## v1.0
- 12 agents, `/ultron`, `/ultron-evolve`, `/ultron-status`, four-tier policy as prompts, markdown memory, three workflows
