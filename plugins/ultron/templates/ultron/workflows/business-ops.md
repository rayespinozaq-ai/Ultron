# Workflow: weekly operations review (department 03)

Run with: `/ultron run the weekly operations review`

| Step | Agent | Output | Tier |
|---|---|---|---|
| 1 | `operator` | Week's numbers from accounting and field tools: revenue, jobs, open and overdue invoices, cash | 0 |
| 2 | `operator` | Follow-up list for overdue invoices, with a draft message for each | 1 |
| 3 | `researcher` | Anything unusual explained (a missing week, a spike), with the source rows | 0 |
| 4 | `critic` | Numbers reconcile to their source; every figure dated | 0 |
| 5 | `operator` | Queue entries for each message or record change the human should approve | 2 |
| 6 | `memory-keeper` | Run log, open items | 1 |
