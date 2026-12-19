# Workflow: trading desk (department 01)

Run with: `/ultron run the trading desk workflow`

| Step | Agent | Output | Tier |
|---|---|---|---|
| 1 | `trader` | Regime (Risk-On, Neutral, Risk-Off) from live index data, with as-of date | 0 |
| 2 | `researcher` | News and catalysts for the watchlist, with sources | 0 |
| 3 | `trader` | Graded setups; a full plan for each A or B setup, sized with `ultron.py size` | 0 |
| 4 | `critic` | Check every plan has entry, stop, targets, size, max loss, as-of date and invalidation | 0 |
| 5 | `trader` | Paper trades opened for the plans the human picks (`ultron.py paper open`); open paper trades reviewed against their stops | 1 |
| 6 | `memory-keeper` | Journal lines, lessons, run index | 1 |

No step places an order. The human decides and trades in their own account.
