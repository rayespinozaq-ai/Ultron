# Ultron memory

Plain markdown and JSONL, versioned in git, so you can read and edit everything Ultron "knows".

| File | Holds | Written by |
|---|---|---|
| `profile.md` | Your businesses, goals, tools, voice and standing rules. **Fill this in first.** | You |
| `learnings.md` | What worked, what didn't, and why. One line per lesson, newest first. | `memory-keeper` |
| `decisions.md` | Decisions made, with the date and the reason. | `memory-keeper` |
| `open-items.md` | Work in progress, blocked items, follow-ups with dates. | `memory-keeper` |
| `runs/YYYY-MM-DD-<slug>.md` | One log per run: objective, plan, agents, results, Critic score. | `memory-keeper` |
| `runs/index.jsonl` | One line per run with scores, for metrics and the Evolver. | `ultron.py run-log` |

Recall: `python3 ultron/bin/ultron.py recall <words>` returns the most relevant lines with their file and line number.

Rules: no passwords, API keys, card or bank numbers, or government IDs, ever. Keep client personal details to what the work needs. `ultron.py eval` scans for these.
