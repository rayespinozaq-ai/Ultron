#!/usr/bin/env python3
"""Ultron hooks: pre (Guardian gate), post (audit ledger), session (status brief).

Does nothing in projects where Ultron is not set up. Fails open on its own
errors for reads and closed for nothing: a hook crash never blocks work, and
Claude Code's own permission rules still apply underneath.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ultron as U  # noqa: E402


def out(obj):
    print(json.dumps(obj))
    sys.exit(0)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "pre"
    try:
        data = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        data = {}
    root = U.find_root(Path(data.get("cwd") or "."))
    if not root:
        sys.exit(0)
    tool = data.get("tool_name", "")
    inp = data.get("tool_input") or {}
    ledger = root / "ultron" / "ledger" / "audit.jsonl"
    pol = U.load_policy(root)

    if mode == "pre":
        v = U.classify(tool, inp, pol, halted=(root / "ultron" / "guardian" / "HALT").exists(),
                       tier2_today=U.tier2_today(root))
        if v["decision"] == "pass":
            sys.exit(0)
        U.append_jsonl(ledger, {"ts": U.now(), "event": "gate", "decision": v["decision"], "tier": v["tier"],
                                "tool": tool, "summary": U.summarize_input(tool, inp), "reason": v["reason"],
                                "session": data.get("session_id", "")})
        out({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": v["decision"],
                                    "permissionDecisionReason": "Ultron Guardian · " + v["reason"]}})

    if mode == "post":
        v = U._classify(tool, inp, pol)
        if v["tier"] == 2:
            U.append_jsonl(ledger, {"ts": U.now(), "event": "executed", "decision": "ran", "tier": 2, "tool": tool,
                                    "summary": U.summarize_input(tool, inp), "session": data.get("session_id", "")})
        sys.exit(0)

    if mode == "session":
        s = U.status(root)
        overdue = sum(1 for i in s["open_items"] if i["overdue"])
        lines = [f"Ultron v{s['version']} is set up in this project (ultron/). Entry point: /ultron <objective>.",
                 f"Approval queue: {len(s['approvals'])} waiting. Open items: {len(s['open_items'])} ({overdue} overdue). "
                 f"Runs recorded: {s['metrics']['runs']}. Pending upgrade proposals: {len(s['proposals'])}."]
        if s["halted"]:
            lines.append("ULTRON IS HALTED: only reading is allowed until a human deletes ultron/guardian/HALT.")
        if s["profile_blank"]:
            lines.append("ultron/memory/profile.md is still the blank template.")
        lines.append("The Guardian hook gates tool calls: Tier 2 (send, post, deploy, writes to systems of record) asks the human; Tier 3 is blocked.")
        out({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "\n".join(lines)}})


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:  # never break the session because of a hook bug
        print(f"ultron hook error: {e}", file=sys.stderr)
        sys.exit(0)
