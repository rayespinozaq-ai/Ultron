---
description: "Build the Ultron command center: a single HTML page with the approval queue, the 12 agents and their scores, recent runs, memory, the paper desk and the Guardian ledger."
---

Run `python3 ultron/bin/ultron.py dashboard`. It writes `ultron/dashboard/index.html` from the project's own files; every number on the page is read from them.

Then show the page to the human: open or send the file if this surface can, otherwise give its path. Do not edit the HTML by hand, and do not add numbers that are not in the project's files.
