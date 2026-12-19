# Workflow: daily brief

Run with `/ultron-brief`, by hand or on a schedule. Read-only apart from drafts and queue entries.

| Step | Agent | Output | Tier |
|---|---|---|---|
| 1 | `trader` | Market regime, and up to 3 graded setups from the watchlist, live data with as-of dates | 0 |
| 2 | `operator` | Yesterday's numbers from connected apps (jobs, revenue, open invoices), in the profile's report format | 0 |
| 3 | `sales` | Pipeline counts by stage, follow-ups due today as drafts | 1 |
| 4 | `marketer` | Today's scheduled content and yesterday's results | 0 |
| 5 | `critic` | PASS or REVISE on the combined brief | 0 |
| 6 | `memory-keeper` | Run log, open items, run index | 1 |

Steps 1–4 run in parallel. Any step with no connected data source says so in one line and is skipped. Output: one screen, numbers first, the approval queue at the bottom.
