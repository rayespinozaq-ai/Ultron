# Ultron

One objective in, twelve agents at work, and you approve anything that leaves the building.

Ultron is a Claude Code plugin: a master orchestrator (`/ultron`) and 12 specialist agents, with a Guardian enforced by a hook on every tool call, an audit ledger, a kill switch, an approval queue, ranked memory, a paper trading desk, an eval suite and a dashboard. [`MASTER_PROMPT.md`](MASTER_PROMPT.md) is the specification it was built from.

## Install

In Claude Code:

```
/plugin marketplace add rayespinozaq-ai/Ultron
/plugin install ultron@ultron-marketplace
```

Then, in each project where you want it:

```
/ultron-init
```

Fill in `ultron/memory/profile.md`. Every agent reads it.

Needs `python3` (3.9 or later, standard library only).

## Commands

| Command | What it does |
|---|---|
| `/ultron <objective>` | Goal → Plan → Execute → Review → Improve |
| `/ultron-brief` | Daily brief: market regime, yesterday's numbers, pipeline, content, approvals. Safe to schedule |
| `/ultron-approve [id]` | Clear the approval queue, one action at a time |
| `/ultron-status` | Approvals, open items, recent runs, lessons, proposals |
| `/ultron-dashboard` | Builds `ultron/dashboard/index.html`, the command center |
| `/ultron-evolve [focus]` | Audit → propose → test → apply what you approve |
| `/ultron-eval [scenario]` | Policy cases, agent lint, memory hygiene; optional scored scenario |
| `/ultron-halt [reason]` | Kill switch. Only a human resumes |

## The 12 agents

| # | Agent | Job | Writes |
|---|---|---|---|
| 01 | architect | Plans with owners, acceptance checks and tiers | nothing |
| 02 | builder | Code and tests on the working branch | repo |
| 03 | researcher | Sourced, dated findings | nothing |
| 04 | trader | Regime, setups, sized plans, paper trades | paper ledger |
| 05 | creator | Scripts, captions, designs | drafts |
| 06 | operator | Reports and workflows across your apps | drafts, queue |
| 07 | marketer | Campaigns, calendars, results | drafts, queue |
| 08 | sales | Leads, outreach, pipeline | drafts, queue |
| 09 | memory-keeper | Run logs, lessons, decisions, metrics | memory |
| 10 | critic | PASS or REVISE, with a score | nothing |
| 11 | evolver | Upgrade proposals with tests | proposals |
| 12 | guardian | Tiers every plan; blocks or asks | nothing |

Every agent ends with the same five fields: RESULT, EVIDENCE, CONFIDENCE, NEEDS YOU, OPEN.

## Guardian

| Tier | Examples | What happens |
|---|---|---|
| 0 Think | read files, search, read email, reports, quotes | runs |
| 1 Draft | code, drafts, memory, paper trades | runs |
| 2 Act | send, reply, post, schedule, calendar, accounting writes, deploy, push to main, paid generation | the hook raises a permission prompt |
| 3 Never | live orders, moving money, force-push, hard reset, recursive deletes, reading `.env` | the hook blocks it |

The hook (`plugins/ultron/scripts/hook.py`) is active only in projects that have `ultron/guardian/`. It classifies a tool call from the tool's name and input, so it covers connectors it has never seen (`*_send_*`, `*_delete_*`, `place_order`…). Tier 3 rules are built in and cannot be removed by editing `policy.json`. The hook never auto-approves: anything it lets through still goes through Claude Code's own permission rules.

Also enforced: a daily cap on Tier 2 actions (25), `ultron/guardian/HALT` as a kill switch, and an audit ledger in `ultron/ledger/audit.jsonl` of every gated call and every Tier 2 action that ran.

It is a guardrail, not a sandbox. A shell command written to disguise what it does can get past pattern rules, so keep your permission mode where you are comfortable and read the ledger.

## Running around the clock

A scheduled run cannot answer a permission prompt, so it cannot send. It reads, drafts and files each outbound action in `ultron/approvals/pending/`. You clear them with `/ultron-approve`.

## What it will not do

The reference graphics show live P&L and agents that trade, post and send leads on their own. Ultron researches, plans, drafts and paper-trades on its own; you approve every send, post, booking, payment and deployment, and it never places a real order or moves money.

## Layout

```
.claude-plugin/marketplace.json
plugins/ultron/
  agents/         12 agents
  commands/       9 commands
  hooks/          PreToolUse, PostToolUse, SessionStart
  scripts/        ultron.py (engine), hook.py
  templates/      what /ultron-init creates in a project
tests/            python3 -m unittest discover -s tests
```

In a project, `/ultron-init` creates `ultron/` with `guardian/`, `memory/`, `workflows/` (one per department), `evals/`, `evolution/`, `approvals/`, `drafts/`, `trading/`, `ledger/`, `dashboard/` and `bin/ultron.py`.

## Engine

`python3 ultron/bin/ultron.py --help`. Highlights:

```
recall <words>                      ranked memory search
run-log / metrics                   per-run and per-agent scores
queue add|list|resolve              approval queue
size --account --entry --stop       position size, regime-scaled
paper open|close|list|stats         simulated trades
eval -v                             the deterministic test suite
gate --tool X --input '{...}'       ask the Guardian about one call
dashboard                           build the command center
```

## Tests

```
python3 -m unittest discover -s tests -v
claude plugin validate plugins/ultron
```

Research and education only. Not financial advice.
