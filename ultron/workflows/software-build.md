# Workflow: build a tool (department 04)

Run with: `/ultron build <what>`

| Step | Agent | Output | Tier |
|---|---|---|---|
| 1 | `architect` | Design: smallest useful version, files, tests, risks | 0 |
| 2 | `researcher` | Existing libraries or skills that already do it (only if step 1 lists unknowns) | 0 |
| 3 | `builder` | Code and tests on the working branch; real test output | 1 |
| 4 | `critic` | Runs the tests, reads the diff, checks the acceptance criteria | 0 |
| 5 | `builder` | Fixes, at most 2 loops | 1 |
| 6 | human | Deploy, publish, merge or open a pull request | 2 |
| 7 | `memory-keeper` | Run log, decisions | 1 |
