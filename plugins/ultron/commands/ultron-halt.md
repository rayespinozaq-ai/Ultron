---
description: "Ultron kill switch. Stops every write, send and shell command in this project until a human deletes ultron/guardian/HALT."
argument-hint: "[reason]"
---

Run `python3 ultron/bin/ultron.py halt --reason "$ARGUMENTS"` and report its output.

Then tell the human: Ultron can now only read. To resume, they delete `ultron/guardian/HALT` themselves (for example by typing `! rm ultron/guardian/HALT`). You cannot remove it; the Guardian hook blocks that.
