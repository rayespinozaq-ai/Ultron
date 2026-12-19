---
description: "Clear Ultron's approval queue: review each waiting outbound action (email, post, booking, record, deployment) and approve, edit or reject it, one at a time."
argument-hint: "[queue id, e.g. A0003, to handle one item]"
---

Walk the human through the approval queue. Focus: $ARGUMENTS

1. Run `python3 ultron/bin/ultron.py queue list`. If it is empty, say so and stop.
2. For each item (or only the one named), show: id, agent, the exact action, the target, the cost if any, and the full text of the draft file. Then ask: approve, edit, reject or skip.
3. **Approve:** perform exactly that one action with the right tool. The Guardian hook will raise its own permission prompt; that is expected. When the tool result confirms it, run `python3 ultron/bin/ultron.py queue resolve <id> done --note "<what the tool returned>"`. If the tool fails, leave the item pending and report the error.
4. **Edit:** change the draft file as told, show it again, and ask again.
5. **Reject:** `python3 ultron/bin/ultron.py queue resolve <id> rejected --note "<reason>"`.
6. Never batch. One yes covers one item. Never perform an action the queue item does not describe.
7. Finish with a count: done, rejected, still waiting.
