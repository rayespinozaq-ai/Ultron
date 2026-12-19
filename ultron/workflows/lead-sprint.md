# Workflow: lead sprint (department 06)

Run with: `/ultron find and qualify new leads`

| Step | Agent | Output | Tier |
|---|---|---|---|
| 1 | `researcher` | 15–25 candidate businesses matching the ideal customer in the profile, with sources | 0 |
| 2 | `sales` | A/B/C scores with reasons; the top 10 get personalised drafts in `ultron/drafts/` | 1 |
| 3 | `critic` | Each draft checked for accuracy, personalisation and tone | 0 |
| 4 | `guardian` | Volume ≤ 10 and every send waiting in the queue | 0 |
| 5 | human | `/ultron-approve`: which drafts are sent, and by whom | 2 |
| 6 | `memory-keeper` | Leads and follow-up dates into open items | 1 |
