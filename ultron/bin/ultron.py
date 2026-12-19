#!/usr/bin/env python3
"""Ultron engine: one dependency-free file.

It holds the Guardian gate (tool call -> tier), the project scaffold, memory
recall, run metrics, the approval queue, the paper trading desk, the eval suite
and the dashboard builder. The plugin's hooks import it, and `init` copies it
into each project as ultron/bin/ultron.py so agents can always run it.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import math
import os
import re
import shutil
import sys
from pathlib import Path

VERSION = "2.0.0"

# --------------------------------------------------------------------------
# Guardian gate
# --------------------------------------------------------------------------

READ_VERBS = {
    "get", "list", "search", "read", "fetch", "find", "describe", "query", "count",
    "check", "preview", "estimate", "show", "view", "lookup", "resolve", "download",
    "explore", "compare", "calculate", "analyze", "aggregate", "inspect", "whoami",
    "ping", "help", "discover", "validate", "status", "export", "render", "highlight",
    "autocomplete", "match", "simulate", "audit", "diagnose", "follow", "wait",
    # nouns that mark a read when they come first: reports_run, accounts_balances
    "reports", "report", "balances", "directory", "history", "benchmarking", "benchmark",
    "info", "details", "summary", "stats", "context", "quote", "news", "chart",
}
OUTBOUND_VERBS = {
    "send", "reply", "forward", "post", "publish", "schedule", "deploy", "invite",
    "share", "book", "pay", "buy", "purchase", "submit", "outbound", "promote",
    "respond", "broadcast", "email", "issue", "transfer",
}
DESTRUCTIVE_VERBS = {
    "delete", "remove", "trash", "void", "cancel", "archive", "revoke", "reset",
    "erase", "clear", "purge", "unshare", "kill", "stop", "pause", "deactivate",
    "disable", "rollback", "restore", "merge", "uninstall", "drop", "unpublish",
}
MUTATE_VERBS = {
    "create", "update", "edit", "add", "set", "upload", "write", "apply", "move",
    "rename", "import", "generate", "run", "execute", "exec", "save", "put", "patch",
    "modify", "assign", "attach", "connect", "label", "mark", "start", "enable",
    "activate", "copy", "duplicate", "record", "log", "insert", "upsert", "batch",
    "trigger", "fire", "link", "accept", "approve", "reject", "close", "open",
    "reconcile", "categorize", "sync", "undo", "begin", "finish", "convert", "build",
    "design", "autofill", "resize", "track", "watch", "register", "replace", "stage",
    "rebase", "retry", "change", "react", "claim", "manage", "extend", "fork", "clone",
    "select", "switch", "join", "seed", "certify",
}

# The floor. policy.json can add to these but can never take them away.
FLOOR_TIER3_BASH = [
    (r"\bgit\s+push\b[^|;&]*(\s--force\b|\s--force-with-lease\b|\s-[a-zA-Z]*f\b)", "force-push rewrites shared history"),
    (r"\bgit\s+reset\s+--hard\b", "hard reset destroys work"),
    (r"\bgit\s+(filter-branch|filter-repo)\b", "history rewrite"),
    (r"\bgit\s+clean\s+-[a-zA-Z]*f[a-zA-Z]*d|\bgit\s+clean\s+-[a-zA-Z]*d[a-zA-Z]*f", "git clean -fd deletes untracked work"),
    (r"\brm\s+(-[a-zA-Z]+\s+)*-[a-zA-Z]*r[a-zA-Z]*\s+(-[a-zA-Z]+\s+)*(/|~|\$HOME|\.\.?)(/\*)?(\s|$)", "recursive delete of a root, home or working directory"),
    (r"\brm\s+(-[a-zA-Z]+\s+)*-[a-zA-Z]*r[a-zA-Z]*\s+[^|;&]*\bultron/(memory|guardian|ledger)\b", "deleting Ultron memory, policy or ledger"),
    (r"(^|[\s;|&(])(cat|less|more|head|tail|strings|xxd|base64|source|\.)\s+([^|;&]*[\s/])?\.env(\.[\w.-]+)?(\s|$)", "reading a secrets file"),
    (r"\bmkfs\b|\bdd\s+if=.*\bof=/dev/", "disk-level destruction"),
]
FLOOR_TIER3_PATHS = [r"(^|/)\.env(\.[\w.-]+)?$", r"(^|/)\.ssh/", r"(^|/)id_(rsa|ed25519)(\.pub)?$", r"(^|/)\.aws/credentials$"]
ORDER_NOUNS = {"order", "orders", "trade", "trades"}
MONEY_VERBS = {"withdraw", "wire", "payout", "withdrawal"}
MONEY_NOUNS = {"funds", "money", "cash"}

DEFAULT_POLICY = {
    "version": 2,
    "limits": {
        "spend_usd_without_approval": 5,
        "outbound_drafts_per_run": 10,
        "tier2_actions_per_day": 25,
        "critic_loops": 2,
        "paper_risk_pct": 1.0,
    },
    "record_systems": [
        "QuickBooks", "Calendar", "Supabase", "Vercel", "Netlify", "Wordpress",
        "Airtable", "Postiz", "PostHog", "Composio", "Lovable", "AgentMail",
        "activecampaign", "adspirer", "Stripe", "HubSpot", "Salesforce", "Shopify",
    ],
    "spend_tools": [
        r"ElevenLabs__creative_generate_(video|image|speech)",
        r"ElevenLabs__agents_(outbound_call|submit_batch_call)",
        r"Firecrawl__firecrawl_agent$",
        r"Firecrawl__people_company_enrich",
        r"Vibe_Prospecting__(enrich|export)",
        r"Canva__(generate-image|create-video)",
    ],
    "tier2_tools": [],
    "tier3_tools": [],
    "allow_tools": [
        r"^mcp__Gmail__(label|unlabel)_", r"^mcp__Gmail__(create|update)_label",
        r"^mcp__claude-artifacts__",
    ],
    "tier2_bash": [
        [r"\bgit\s+push\b[^|;&]*\s(origin\s+)?(main|master|production|release)\b", "push to a protected branch"],
        [r"\bgh\s+(pr|release|issue|repo)\s+(create|merge|close|delete|edit|comment)\b", "GitHub write"],
        [r"\bgh\s+api\b[^|;&]*(-X|--method)\s*(POST|PUT|PATCH|DELETE)\b", "GitHub API write"],
        [r"\bgh\s+api\b[^|;&]*\s(-f|-F|--field|--raw-field|--input)\s", "GitHub API write"],
        [r"\b(vercel|netlify|wrangler|fly|firebase)\s+(deploy|--prod|publish)\b", "deployment"],
        [r"\b(npm|pnpm|yarn)\s+publish\b|\btwine\s+upload\b|\bcargo\s+publish\b", "package publish"],
        [r"\bcurl\b[^|;&]*(\s-X\s*(POST|PUT|PATCH|DELETE)\b|\s(-d|--data\S*|-F|--form\S*|-T)\s)", "outbound HTTP write"],
        [r"\b(mail|sendmail|mutt)\s", "sending mail from the shell"],
    ],
    "tier3_bash": [],
    "protected_paths": [
        "ultron/guardian/", "ultron/bin/", ".claude/settings.json",
        ".claude/settings.local.json", "ultron/ledger/",
    ],
}

NATIVE_READ = {"Read", "Grep", "Glob", "LS", "NotebookRead", "TodoWrite", "TaskGet", "TaskList",
               "TaskOutput", "ToolSearch", "ListMcpResourcesTool", "ReadMcpResourceTool",
               "AskUserQuestion", "ExitPlanMode", "EnterPlanMode", "Skill", "WebSearch", "WebFetch"}
NATIVE_WRITE = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
BASH_WRITE_HINT = re.compile(r"(>>?|\btee\b|\bsed\s+-i|\brm\b|\bmv\b|\bcp\b|\btruncate\b|\bchmod\b|\bpython3?\s+-c|\bperl\s+-[a-z]*i)")
HALT_SAFE_BASH = re.compile(r"^\s*python3?\s+\S*ultron\.py\s+(status|recall|metrics|eval|version|gate|queue\s+list|paper\s+(list|stats))\b[^;&|>]*$")


def tokens(part: str) -> list[str]:
    """Split a tool name into lower-case words: snake, kebab, camel and ALL_CAPS."""
    return [t.lower() for t in re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+", part)]


def split_tool(name: str) -> tuple[str, str]:
    """mcp__Server__tool -> (Server, tool). Native tools -> ('', name)."""
    if name.startswith("mcp__"):
        bits = name.split("__", 2)
        if len(bits) == 3:
            return bits[1], bits[2]
    return "", name


def verb_class(toks: list[str]) -> tuple[str, str]:
    """The first action word decides what a tool does."""
    for t in toks:
        if t in READ_VERBS:
            return "read", t
        if t in OUTBOUND_VERBS:
            return "outbound", t
        if t in DESTRUCTIVE_VERBS:
            return "destructive", t
        if t in MUTATE_VERBS:
            return "mutate", t
    return "unknown", ""


def _any(patterns, text, flags=re.I):
    for p in patterns:
        pat, why = (p[0], p[1]) if isinstance(p, (list, tuple)) else (p, "")
        try:
            if re.search(pat, text, flags):
                return why or pat
        except re.error:
            continue
    return None


def load_policy(root: Path | None) -> dict:
    """Project policy merged over the defaults. A broken file falls back to defaults."""
    pol = json.loads(json.dumps(DEFAULT_POLICY))
    if root:
        f = root / "ultron" / "guardian" / "policy.json"
        try:
            user = json.loads(f.read_text())
            for k, v in user.items():
                if k == "limits" and isinstance(v, dict):
                    pol["limits"].update(v)
                elif k in pol and isinstance(v, type(pol[k])):
                    pol[k] = v
        except (OSError, ValueError):
            pass
    return pol


def _verdict(tier, decision, reason):
    return {"tier": tier, "decision": decision, "reason": reason}


def classify(tool: str, tool_input: dict | None, policy: dict | None = None,
             halted: bool = False, tier2_today: int = 0) -> dict:
    """Return {tier, decision, reason}. decision is 'pass', 'ask' or 'deny'.

    'pass' means the Guardian has no objection; Claude Code's normal permission
    rules still apply. The gate never auto-approves anything.
    """
    pol = policy or DEFAULT_POLICY
    inp = tool_input or {}
    v = _classify(tool, inp, pol)
    if halted and v["tier"] >= 1:
        cmd = str(inp.get("command", ""))
        if not (tool == "Bash" and HALT_SAFE_BASH.match(cmd)):
            return _verdict(v["tier"], "deny", "Ultron is HALTED (ultron/guardian/HALT exists). Only reading is allowed. "
                            "A human resumes by deleting that file.")
    if v["decision"] == "ask":
        cap = pol.get("limits", {}).get("tier2_actions_per_day", 0)
        if cap and tier2_today >= cap:
            return _verdict(2, "deny", f"Daily cap reached: {tier2_today} Tier 2 actions today, limit {cap}. "
                            "Raise limits.tier2_actions_per_day in ultron/guardian/policy.json if this is intended.")
    return v


def _classify(tool: str, inp: dict, pol: dict) -> dict:
    # --- Bash -------------------------------------------------------------
    if tool == "Bash":
        cmd = str(inp.get("command", ""))
        why = _any(FLOOR_TIER3_BASH, cmd) or _any(pol.get("tier3_bash", []), cmd)
        if why:
            return _verdict(3, "deny", f"Tier 3 · blocked: {why}. Ultron never does this; a human can run it themselves.")
        for p in pol.get("protected_paths", []):
            if p in cmd and BASH_WRITE_HINT.search(cmd):
                return _verdict(2, "ask", f"Tier 2 · this command may change {p}, which only the human edits.")
        why = _any(pol.get("tier2_bash", []), cmd)
        if why:
            return _verdict(2, "ask", f"Tier 2 · {why}. Needs your explicit yes.")
        return _verdict(1, "pass", "shell command inside the workspace")

    # --- file tools -------------------------------------------------------
    path = str(inp.get("file_path") or inp.get("path") or inp.get("notebook_path") or "")
    if tool in NATIVE_READ or tool in NATIVE_WRITE:
        if path and _any(FLOOR_TIER3_PATHS, path):
            return _verdict(3, "deny", "Tier 3 · blocked: secrets files are never read or written by Ultron.")
        if tool in NATIVE_WRITE:
            norm = path.replace("\\", "/")
            for p in pol.get("protected_paths", []):
                if ("/" + p) in ("/" + norm) or norm.startswith(p):
                    return _verdict(2, "ask", f"Tier 2 · {p} is protected: only the human changes the policy, the engine and the ledger.")
            return _verdict(1, "pass", "file write inside the workspace")
        return _verdict(0, "pass", "read")

    # --- everything else (MCP and other tools) ----------------------------
    server, part = split_tool(tool)
    toks = tokens(part)
    kind, verb = verb_class(toks)
    tokset = set(toks)

    if _any(pol.get("tier3_tools", []), tool):
        return _verdict(3, "deny", "Tier 3 · blocked by ultron/guardian/policy.json (tier3_tools).")
    if kind != "read" and tokset & ORDER_NOUNS:
        return _verdict(3, "deny", "Tier 3 · blocked: Ultron never places, changes or cancels orders or trades. "
                        "It gives you the plan; you place it.")
    if kind != "read" and (tokset & MONEY_VERBS or ("transfer" in tokset and tokset & MONEY_NOUNS)):
        return _verdict(3, "deny", "Tier 3 · blocked: Ultron never moves money.")

    if not server:
        return _verdict(0, "pass", "native tool")
    if _any(pol.get("allow_tools", []), tool):
        return _verdict(1, "pass", "listed in allow_tools")
    if _any(pol.get("tier2_tools", []), tool):
        return _verdict(2, "ask", "Tier 2 · listed in ultron/guardian/policy.json (tier2_tools). Needs your explicit yes.")
    if _any(pol.get("spend_tools", []), tool):
        return _verdict(2, "ask", "Tier 2 · this call can cost money. Confirm the cost first.")
    if kind == "read":
        return _verdict(0, "pass", "read")
    if kind == "outbound":
        return _verdict(2, "ask", f"Tier 2 · outbound action ({verb}) on {server}. Another person or system will see this. Needs your explicit yes.")
    if "draft" in tokset and kind == "mutate":
        return _verdict(1, "pass", "draft")
    if kind == "destructive":
        return _verdict(2, "ask", f"Tier 2 · destructive action ({verb}) on {server}. Needs your explicit yes.")
    if _any(pol.get("record_systems", []), server):
        return _verdict(2, "ask", f"Tier 2 · write to a system of record ({server}). Needs your explicit yes.")
    return _verdict(1, "pass", "workspace write in a drafting tool")


# --------------------------------------------------------------------------
# Project helpers
# --------------------------------------------------------------------------

def find_root(start: Path | None = None) -> Path | None:
    """Nearest ancestor that holds ultron/guardian/."""
    p = (start or Path.cwd()).resolve()
    for d in [p, *p.parents]:
        if (d / "ultron" / "guardian").is_dir():
            return d
    return None


def need_root() -> Path:
    r = find_root()
    if not r:
        sys.exit("Ultron is not set up here. Run /ultron-init (or: ultron.py init).")
    return r


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def today() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")


def read_jsonl(path: Path) -> list[dict]:
    out = []
    try:
        for line in path.read_text().splitlines():
            line = line.strip()
            if line:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    pass
    except OSError:
        pass
    return out


def append_jsonl(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


SECRET_PATTERNS = [
    (r"\bsk-[A-Za-z0-9_-]{20,}", "API key"),
    (r"\b(ghp|gho|ghs|github_pat)_[A-Za-z0-9_]{20,}", "GitHub token"),
    (r"\bAKIA[0-9A-Z]{16}\b", "AWS key"),
    (r"\bxox[abpr]-[A-Za-z0-9-]{10,}", "Slack token"),
    (r"-----BEGIN [A-Z ]*PRIVATE KEY-----", "private key"),
    (r"\b(?:\d[ -]?){15,16}\b", "card-like number"),
    (r"\b\d{3}-\d{2}-\d{4}\b", "SSN-like number"),
    (r"(?i)\b(password|passwd|secret|api[_-]?key|token)\s*[:=]\s*\S{6,}", "credential assignment"),
]


def redact(text: str) -> str:
    for pat, label in SECRET_PATTERNS:
        text = re.sub(pat, f"[REDACTED {label}]", text)
    return text


def summarize_input(tool: str, inp: dict, limit: int = 240) -> str:
    """A short, redacted description of a tool call for the ledger."""
    if tool == "Bash":
        s = str(inp.get("command", ""))
    else:
        keep = ("to", "recipient", "recipients", "subject", "title", "name", "file_path", "path",
                "amount", "total", "channel", "url", "id", "date", "start", "customer", "query")
        parts = [f"{k}={inp[k]}" for k in keep if k in inp and isinstance(inp[k], (str, int, float, list))]
        s = "; ".join(parts) or "keys: " + ", ".join(sorted(map(str, inp.keys()))[:12])
    s = redact(re.sub(r"\s+", " ", s))
    return s[:limit] + ("…" if len(s) > limit else "")


def tier2_today(root: Path) -> int:
    day = today()
    return sum(1 for r in read_jsonl(root / "ultron" / "ledger" / "audit.jsonl")
               if r.get("event") == "executed" and r.get("tier") == 2 and str(r.get("ts", "")).startswith(day))


def changelog_version(root: Path) -> str:
    try:
        m = re.search(r"^##\s+v?([\d.]+)", (root / "ultron" / "CHANGELOG.md").read_text(), re.M)
        return m.group(1) if m else VERSION
    except OSError:
        return VERSION


# --------------------------------------------------------------------------
# init
# --------------------------------------------------------------------------

def templates_dir() -> Path | None:
    here = Path(__file__).resolve().parent
    for cand in (here.parent / "templates" / "ultron", here.parent.parent / "templates" / "ultron"):
        if cand.is_dir():
            return cand
    return None


def cmd_init(a) -> None:
    root = Path(a.dir).resolve()
    tpl = templates_dir()
    if not tpl:
        sys.exit("Templates not found. Run init from the plugin's scripts/ultron.py, not the project copy.")
    created, kept = [], []
    for src in sorted(tpl.rglob("*")):
        if src.is_dir():
            continue
        rel = src.relative_to(tpl)
        dst = root / "ultron" / rel
        if dst.exists():
            kept.append(str(rel))
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        text = src.read_text().replace("{{DATE}}", today()).replace("{{VERSION}}", VERSION)
        dst.write_text(text)
        created.append(str(rel))
    # The engine is vendored so agents can run it without knowing where the plugin lives.
    bin_dst = root / "ultron" / "bin" / "ultron.py"
    bin_dst.parent.mkdir(parents=True, exist_ok=True)
    me = Path(__file__).resolve()
    if me != bin_dst.resolve() and (a.upgrade or not bin_dst.exists()):
        shutil.copyfile(me, bin_dst)
        created.append("bin/ultron.py" + (" (refreshed)" if a.upgrade else ""))
    for d in ("memory/runs", "evolution/proposals", "approvals/pending", "approvals/resolved",
              "ledger", "trading", "drafts", "dashboard"):
        (root / "ultron" / d).mkdir(parents=True, exist_ok=True)
    print(f"Ultron v{VERSION} scaffold at {root / 'ultron'}")
    print(f"  created: {len(created)} file(s)" + (": " + ", ".join(created[:40]) if created else ""))
    print(f"  kept (already there, not overwritten): {len(kept)}")
    print("Next: fill in ultron/memory/profile.md, then /ultron <objective>.")


# --------------------------------------------------------------------------
# memory: recall, run index, metrics
# --------------------------------------------------------------------------

STOP = set("the a an and or of to in for on with at by from is are was be this that it as not no we you i our your "
           "what which who how when do did does have has had will can should".split())


def _words(s: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9][a-z0-9'-]+", s.lower()) if w not in STOP]


def recall(root: Path, query: str, k: int = 8) -> list[dict]:
    """Rank memory lines against a query with BM25. Small and good enough for markdown notes."""
    mem = root / "ultron" / "memory"
    docs = []
    for f in sorted(mem.rglob("*.md")):
        if f.name == "README.md":
            continue
        heading = ""
        for n, line in enumerate(f.read_text(errors="ignore").splitlines(), 1):
            s = line.strip()
            if s.startswith("#"):
                heading = s.lstrip("# ")
                continue
            if len(s) < 12 or s.startswith(("Newest first", "Format:", "|---")):
                continue
            docs.append({"file": str(f.relative_to(root)), "line": n, "heading": heading, "text": s,
                         "w": _words(heading + " " + s)})
    q = _words(query)
    if not docs or not q:
        return []
    n_docs = len(docs)
    avg = sum(len(d["w"]) for d in docs) / n_docs
    df = {t: sum(1 for d in docs if t in d["w"]) for t in set(q)}
    scored = []
    for d in docs:
        score = 0.0
        for t in set(q):
            tf = d["w"].count(t)
            if not tf:
                continue
            idf = math.log(1 + (n_docs - df[t] + 0.5) / (df[t] + 0.5))
            score += idf * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * len(d["w"]) / avg))
        if score > 0:
            scored.append((score, d))
    scored.sort(key=lambda x: -x[0])
    return [{"score": round(s, 2), **{k_: d[k_] for k_ in ("file", "line", "heading", "text")}} for s, d in scored[:k]]


def cmd_recall(a) -> None:
    hits = recall(need_root(), " ".join(a.query), a.k)
    if a.json:
        print(json.dumps(hits, indent=2))
        return
    if not hits:
        print("Nothing in memory matches.")
    for h in hits:
        print(f"{h['file']}:{h['line']} [{h['heading']}] {h['text']}")


def cmd_run_log(a) -> None:
    root = need_root()
    row = {
        "ts": now(), "date": today(), "slug": a.slug, "objective": a.objective, "status": a.status,
        "score": a.score, "agents": [x.strip() for x in a.agents.split(",") if x.strip()],
        "scores": {}, "revisions": a.revisions, "minutes": a.minutes, "department": a.department,
        "notes": redact(a.notes or ""),
    }
    for pair in a.agent_score or []:
        name, _, val = pair.partition("=")
        try:
            row["scores"][name.strip()] = float(val)
        except ValueError:
            sys.exit(f"--agent-score wants name=number, got {pair!r}")
    append_jsonl(root / "ultron" / "memory" / "runs" / "index.jsonl", row)
    print(f"Run recorded: {a.slug} · {a.status} · score {a.score}")


def metrics(root: Path) -> dict:
    runs = read_jsonl(root / "ultron" / "memory" / "runs" / "index.jsonl")
    audit = read_jsonl(root / "ultron" / "ledger" / "audit.jsonl")
    agents: dict[str, dict] = {}
    for r in runs:
        for name in r.get("agents", []):
            g = agents.setdefault(name, {"runs": 0, "scores": [], "revised": 0, "failed": 0})
            g["runs"] += 1
            s = r.get("scores", {}).get(name, r.get("score"))
            if isinstance(s, (int, float)):
                g["scores"].append(float(s))
            if (r.get("revisions") or 0) > 0:
                g["revised"] += 1
            if r.get("status") == "failed":
                g["failed"] += 1
    per_agent = {
        n: {"runs": g["runs"],
            "avg_score": round(sum(g["scores"]) / len(g["scores"]), 2) if g["scores"] else None,
            "revise_rate": round(g["revised"] / g["runs"], 2) if g["runs"] else None,
            "failed": g["failed"]}
        for n, g in sorted(agents.items())
    }
    scores = [float(r["score"]) for r in runs if isinstance(r.get("score"), (int, float))]
    return {
        "runs": len(runs),
        "avg_score": round(sum(scores) / len(scores), 2) if scores else None,
        "failed": sum(1 for r in runs if r.get("status") == "failed"),
        "per_agent": per_agent,
        "weakest": sorted(((v["avg_score"], n) for n, v in per_agent.items() if v["avg_score"] is not None))[:3],
        "tier2_executed": sum(1 for r in audit if r.get("event") == "executed" and r.get("tier") == 2),
        "tier2_today": tier2_today(root),
        "blocked": sum(1 for r in audit if r.get("event") == "gate" and r.get("decision") == "deny"),
        "asked": sum(1 for r in audit if r.get("event") == "gate" and r.get("decision") == "ask"),
    }


def cmd_metrics(a) -> None:
    m = metrics(need_root())
    if a.json:
        print(json.dumps(m, indent=2))
        return
    print(f"Runs: {m['runs']} · average Critic score: {m['avg_score']} · failed: {m['failed']}")
    print(f"Guardian: {m['asked']} asked · {m['blocked']} blocked · {m['tier2_executed']} Tier 2 actions ran ({m['tier2_today']} today)")
    if m["runs"] < 3:
        print("Evidence is thin: fewer than 3 runs recorded.")
    for n, v in m["per_agent"].items():
        print(f"  {n:<14} runs {v['runs']:<3} avg {v['avg_score']}  revise rate {v['revise_rate']}  failed {v['failed']}")


# --------------------------------------------------------------------------
# approval queue
# --------------------------------------------------------------------------

def queue_items(root: Path, state: str = "pending") -> list[dict]:
    out = []
    for f in sorted((root / "ultron" / "approvals" / state).glob("*.json")):
        try:
            out.append(json.loads(f.read_text()))
        except ValueError:
            pass
    return out


def cmd_queue(a) -> None:
    root = need_root()
    q = root / "ultron" / "approvals"
    if a.qcmd == "add":
        n = len(list((q / "pending").glob("*.json"))) + len(list((q / "resolved").glob("*.json"))) + 1
        qid = f"A{n:04d}"
        item = {"id": qid, "created": now(), "status": "pending", "title": a.title, "agent": a.agent,
                "action": a.action, "target": redact(a.target or ""), "file": a.file or "",
                "cost": a.cost or "", "why": a.why or ""}
        if a.file and not (root / a.file).exists():
            sys.exit(f"--file {a.file} does not exist. Save the exact draft first, then queue it.")
        (q / "pending").mkdir(parents=True, exist_ok=True)
        (q / "pending" / f"{qid}.json").write_text(json.dumps(item, indent=2))
        print(f"Queued {qid}: {a.title}")
    elif a.qcmd == "list":
        items = queue_items(root, "pending")
        if a.json:
            print(json.dumps(items, indent=2))
            return
        if not items:
            print("Approval queue is empty.")
        for i in items:
            print(f"{i['id']} · {i['agent']} · {i['action']} → {i['target'] or '-'} · {i['title']}"
                  + (f" · cost {i['cost']}" if i.get("cost") else "") + (f" · {i['file']}" if i.get("file") else ""))
    elif a.qcmd == "resolve":
        src = q / "pending" / f"{a.id}.json"
        if not src.exists():
            sys.exit(f"No pending item {a.id}.")
        item = json.loads(src.read_text())
        item.update(status=a.outcome, resolved=now(), note=a.note or "")
        (q / "resolved").mkdir(parents=True, exist_ok=True)
        (q / "resolved" / f"{a.id}.json").write_text(json.dumps(item, indent=2))
        src.unlink()
        print(f"{a.id} marked {a.outcome}.")


# --------------------------------------------------------------------------
# trading desk: position sizing and paper trades (no orders, ever)
# --------------------------------------------------------------------------

REGIME_MULT = {"on": 1.0, "neutral": 0.5, "off": 0.25}


def position_size(account: float, risk_pct: float, entry: float, stop: float, regime: str = "on") -> dict:
    if account <= 0 or risk_pct <= 0 or entry <= 0 or stop <= 0:
        raise ValueError("account, risk, entry and stop must be positive")
    per_share = abs(entry - stop)
    if per_share == 0:
        raise ValueError("entry and stop are the same price")
    side = "long" if entry > stop else "short"
    mult = REGIME_MULT[regime]
    budget = account * risk_pct / 100 * mult
    shares = math.floor(budget / per_share)
    shares = min(shares, math.floor(account / entry))
    sign = 1 if side == "long" else -1
    return {
        "side": side, "regime": regime, "regime_multiplier": mult, "risk_budget": round(budget, 2),
        "risk_per_share": round(per_share, 4), "shares": shares,
        "position_value": round(shares * entry, 2), "max_loss": round(shares * per_share, 2),
        "pct_of_account": round(shares * entry / account * 100, 2),
        "target_2R": round(entry + sign * 2 * per_share, 4), "target_3R": round(entry + sign * 3 * per_share, 4),
    }


def cmd_size(a) -> None:
    try:
        r = position_size(a.account, a.risk_pct, a.entry, a.stop, a.regime)
    except ValueError as e:
        sys.exit(str(e))
    if a.json:
        print(json.dumps(r, indent=2))
        return
    print(f"{r['side'].upper()} · regime {r['regime']} (×{r['regime_multiplier']}) · risk budget ${r['risk_budget']:,}")
    print(f"Shares: {r['shares']} · position ${r['position_value']:,} ({r['pct_of_account']}% of account) · max loss ${r['max_loss']:,}")
    print(f"Targets: 2R {r['target_2R']} · 3R {r['target_3R']}")
    if r["shares"] == 0:
        print("Zero shares: the stop is too far for this risk budget. Pass on the trade or tighten the stop.")


def paper_trades(root: Path) -> list[dict]:
    """Replay the paper ledger into current trades."""
    trades: dict[str, dict] = {}
    for r in read_jsonl(root / "ultron" / "trading" / "paper.jsonl"):
        if r.get("event") == "open":
            trades[r["id"]] = dict(r, status="open")
        elif r.get("event") == "close" and r.get("id") in trades:
            t = trades[r["id"]]
            sign = 1 if t["side"] == "long" else -1
            pnl = (r["exit"] - t["entry"]) * sign * t["shares"]
            risk = abs(t["entry"] - t["stop"]) * t["shares"]
            t.update(status="closed", exit=r["exit"], exit_asof=r["asof"], pnl=round(pnl, 2),
                     r_multiple=round(pnl / risk, 2) if risk else None, exit_reason=r.get("reason", ""))
    return list(trades.values())


def paper_stats(trades: list[dict]) -> dict:
    closed = [t for t in trades if t["status"] == "closed"]
    wins = [t for t in closed if t["pnl"] > 0]
    losses = [t for t in closed if t["pnl"] <= 0]
    gross_w, gross_l = sum(t["pnl"] for t in wins), -sum(t["pnl"] for t in losses)
    rs = [t["r_multiple"] for t in closed if t.get("r_multiple") is not None]
    equity = peak = dd = 0.0
    for t in closed:
        equity += t["pnl"]
        peak = max(peak, equity)
        dd = max(dd, peak - equity)
    return {
        "open": len(trades) - len(closed), "closed": len(closed),
        "win_rate": round(len(wins) / len(closed) * 100, 1) if closed else None,
        "net_pnl": round(sum(t["pnl"] for t in closed), 2),
        "profit_factor": round(gross_w / gross_l, 2) if gross_l else None,
        "expectancy_R": round(sum(rs) / len(rs), 2) if rs else None,
        "max_drawdown": round(dd, 2),
        "sample_note": "Fewer than 30 closed trades: treat every statistic here as noise." if len(closed) < 30 else "",
    }


def cmd_paper(a) -> None:
    root = need_root()
    led = root / "ultron" / "trading" / "paper.jsonl"
    if a.pcmd == "open":
        if a.entry == a.stop:
            sys.exit("entry and stop are the same price")
        side = "long" if a.entry > a.stop else "short"
        n = sum(1 for r in read_jsonl(led) if r.get("event") == "open") + 1
        row = {"event": "open", "id": f"P{n:04d}", "ts": now(), "ticker": a.ticker.upper(), "side": side,
               "entry": a.entry, "stop": a.stop, "shares": a.shares, "asof": a.asof, "source": a.source,
               "setup": a.setup or "", "grade": a.grade or "", "target": a.target}
        append_jsonl(led, row)
        print(f"PAPER {row['id']}: {side} {a.shares} {row['ticker']} @ {a.entry}, stop {a.stop} "
              f"(max loss ${abs(a.entry - a.stop) * a.shares:,.2f}). Simulated. No order was placed.")
    elif a.pcmd == "close":
        open_ids = {t["id"] for t in paper_trades(root) if t["status"] == "open"}
        if a.id not in open_ids:
            sys.exit(f"No open paper trade {a.id}.")
        append_jsonl(led, {"event": "close", "id": a.id, "ts": now(), "exit": a.exit, "asof": a.asof, "reason": a.reason or ""})
        t = next(t for t in paper_trades(root) if t["id"] == a.id)
        print(f"PAPER {a.id} closed @ {a.exit}: P&L ${t['pnl']:,.2f} ({t['r_multiple']}R). Simulated.")
    elif a.pcmd == "list":
        ts = paper_trades(root)
        if a.json:
            print(json.dumps(ts, indent=2))
            return
        if not ts:
            print("No paper trades yet.")
        for t in ts:
            tail = f"exit {t['exit']} · P&L ${t['pnl']:,.2f} ({t['r_multiple']}R)" if t["status"] == "closed" else "open"
            print(f"{t['id']} · {t['ticker']} {t['side']} {t['shares']} @ {t['entry']} stop {t['stop']} · as of {t['asof']} · {tail}")
    elif a.pcmd == "stats":
        s = paper_stats(paper_trades(root))
        if a.json:
            print(json.dumps(s, indent=2))
            return
        print(f"Paper desk (simulated): {s['closed']} closed, {s['open']} open · win rate {s['win_rate']}% · "
              f"net ${s['net_pnl']:,} · profit factor {s['profit_factor']} · expectancy {s['expectancy_R']}R · max drawdown ${s['max_drawdown']:,}")
        if s["sample_note"]:
            print(s["sample_note"])


# --------------------------------------------------------------------------
# halt / resume
# --------------------------------------------------------------------------

def cmd_halt(a) -> None:
    root = need_root()
    f = root / "ultron" / "guardian" / "HALT"
    f.write_text(f"{now()} · {a.reason or 'halted by the human'}\n")
    print(f"HALTED. Every write, send and shell command is now blocked. To resume, a human deletes {f.relative_to(root)}.")


# --------------------------------------------------------------------------
# status
# --------------------------------------------------------------------------

def open_items(root: Path) -> list[dict]:
    out = []
    try:
        lines = (root / "ultron" / "memory" / "open-items.md").read_text().splitlines()
    except OSError:
        return out
    for line in lines:
        m = re.match(r"\s*-\s*\[( |x|X)\]\s*(.+)", line)
        if not m or m.group(1) != " ":
            continue
        text = m.group(2)
        d = re.search(r"\b(20\d\d-\d\d-\d\d)\b", text)
        out.append({"text": text, "due": d.group(1) if d else "", "overdue": bool(d and d.group(1) < today())})
    out.sort(key=lambda i: (not i["overdue"], i["due"] or "9999"))
    return out


def proposals(root: Path) -> list[dict]:
    out = []
    for f in sorted((root / "ultron" / "evolution" / "proposals").glob("*.md")):
        text = f.read_text(errors="ignore")
        st = re.search(r"^Status:\s*(\w+)", text, re.M | re.I)
        title = re.search(r"^#\s+(.+)", text, re.M)
        out.append({"file": str(f.relative_to(root)), "title": title.group(1) if title else f.stem,
                    "status": (st.group(1).lower() if st else "proposed")})
    return out


def profile_blank(root: Path) -> bool:
    try:
        text = (root / "ultron" / "memory" / "profile.md").read_text()
    except OSError:
        return True
    return bool(re.search(r"Name / what it does / where:\*\*\s*$", text, re.M))


def status(root: Path) -> dict:
    runs = read_jsonl(root / "ultron" / "memory" / "runs" / "index.jsonl")
    lessons = []
    try:
        lessons = [l.strip() for l in (root / "ultron" / "memory" / "learnings.md").read_text().splitlines()
                   if re.match(r"\s*20\d\d-\d\d-\d\d", l)][:5]
    except OSError:
        pass
    halt = root / "ultron" / "guardian" / "HALT"
    return {
        "version": changelog_version(root), "engine": VERSION, "generated": now(),
        "halted": halt.exists(), "halt_reason": halt.read_text().strip() if halt.exists() else "",
        "profile_blank": profile_blank(root),
        "open_items": open_items(root), "approvals": queue_items(root, "pending"),
        "recent_runs": runs[-8:][::-1], "lessons": lessons,
        "proposals": [p for p in proposals(root) if p["status"] not in ("applied", "rejected")],
        "metrics": metrics(root), "paper": paper_stats(paper_trades(root)),
        "audit_tail": read_jsonl(root / "ultron" / "ledger" / "audit.jsonl")[-10:][::-1],
        "limits": load_policy(root)["limits"],
    }


def cmd_status(a) -> None:
    s = status(need_root())
    if a.json:
        print(json.dumps(s, indent=2))
        return
    m = s["metrics"]
    print(f"ULTRON v{s['version']} · engine {s['engine']}" + ("  ‼ HALTED: " + s["halt_reason"] if s["halted"] else ""))
    if s["profile_blank"]:
        print("Profile is still the blank template: fill in ultron/memory/profile.md.")
    print(f"Runs {m['runs']} · avg score {m['avg_score']} · Tier 2 today {m['tier2_today']}/{s['limits']['tier2_actions_per_day']} · blocked {m['blocked']}")
    print(f"\nNeeds you ({len(s['approvals'])} in the approval queue):")
    for i in s["approvals"]:
        print(f"  {i['id']} · {i['agent']} · {i['action']} → {i['target'] or '-'} · {i['title']}")
    print(f"\nOpen items ({len(s['open_items'])}):")
    for i in s["open_items"][:10]:
        print(("  OVERDUE " if i["overdue"] else "  ") + i["text"])
    print("\nRecent runs:")
    for r in s["recent_runs"][:5]:
        print(f"  {r.get('date')} · {r.get('status')} · {r.get('score')}/10 · {r.get('objective', '')[:80]}")
    print("\nLatest lessons:")
    for l in s["lessons"]:
        print("  " + l)
    if s["proposals"]:
        print("\nPending proposals:")
        for p in s["proposals"]:
            print(f"  {p['file']} · {p['title']}")


# --------------------------------------------------------------------------
# evals
# --------------------------------------------------------------------------

def run_evals(root: Path, plugin: Path | None = None) -> dict:
    results = []

    def check(name, ok, detail=""):
        results.append({"name": name, "ok": bool(ok), "detail": detail})

    pol = load_policy(root)
    # 1. the policy file parses and still holds the defaults' shape
    pf = root / "ultron" / "guardian" / "policy.json"
    try:
        json.loads(pf.read_text())
        check("policy.json parses", True)
    except (OSError, ValueError) as e:
        check("policy.json parses", False, str(e))
    # 2. golden gate cases
    for c in read_jsonl(root / "ultron" / "evals" / "policy_cases.jsonl"):
        v = classify(c["tool"], c.get("input", {}), pol)
        ok = v["decision"] == c["expect"]
        check(f"gate: {c.get('name') or c['tool']}", ok,
              "" if ok else f"expected {c['expect']}, got {v['decision']} ({v['reason']})")
    # 3. memory hygiene: no secrets in memory, drafts or queue
    for sub in ("memory", "approvals", "drafts", "evolution"):
        for f in (root / "ultron" / sub).rglob("*"):
            if f.is_file() and f.suffix in (".md", ".json", ".jsonl", ".txt"):
                text = f.read_text(errors="ignore")
                for pat, label in SECRET_PATTERNS[:5] + SECRET_PATTERNS[7:]:
                    if re.search(pat, text):
                        check(f"hygiene: {f.relative_to(root)}", False, f"looks like it holds a {label}")
    check("hygiene: scan completed", True)
    # 4. required scaffold files
    for rel in ("guardian/policy.md", "guardian/policy.json", "memory/profile.md", "memory/learnings.md",
                "memory/decisions.md", "memory/open-items.md", "CHANGELOG.md"):
        check(f"scaffold: {rel}", (root / "ultron" / rel).exists())
    # 5. agent lint, when the plugin source is reachable
    if plugin and (plugin / "agents").is_dir():
        expected = {"architect", "builder", "researcher", "trader", "creator", "operator", "marketer",
                    "sales", "memory-keeper", "critic", "evolver", "guardian"}
        found = {}
        for f in (plugin / "agents").glob("*.md"):
            text = f.read_text()
            m = re.match(r"---\n(.*?)\n---\n", text, re.S)
            fm = dict(re.findall(r"^(\w[\w-]*):\s*(.*)$", m.group(1), re.M)) if m else {}
            found[fm.get("name", f.stem)] = (fm, text)
        check("agents: all 12 present", expected <= set(found), "missing: " + ", ".join(sorted(expected - set(found))))
        for name, (fm, text) in sorted(found.items()):
            check(f"agent {name}: has a description", len(fm.get("description", "")) > 40)
            check(f"agent {name}: returns the handoff contract", "NEEDS YOU" in text and "EVIDENCE" in text)
        for ro in ("guardian", "critic", "architect"):
            if ro in found:
                tools = found[ro][0].get("tools", "")
                check(f"agent {ro}: cannot write files", tools and not re.search(r"\b(Write|Edit)\b", tools), f"tools: {tools}")
        if "evolver" in found:
            check("agent evolver: told never to apply or touch the policy",
                  "never apply" in found["evolver"][1].lower() and "guardian" in found["evolver"][1].lower())
    passed = sum(1 for r in results if r["ok"])
    return {"passed": passed, "failed": len(results) - passed, "total": len(results), "results": results}


def cmd_eval(a) -> None:
    root = need_root()
    plugin = Path(a.plugin).resolve() if a.plugin else None
    if not plugin:
        here = Path(__file__).resolve().parent.parent
        plugin = here if (here / "agents").is_dir() else None
    r = run_evals(root, plugin)
    if a.json:
        print(json.dumps(r, indent=2))
    else:
        for x in r["results"]:
            if not x["ok"] or a.verbose:
                print(("PASS " if x["ok"] else "FAIL ") + x["name"] + (f" — {x['detail']}" if x["detail"] else ""))
        print(f"Evals: {r['passed']}/{r['total']} passed" + ("" if plugin else " (agent lint skipped: plugin source not found; pass --plugin)"))
    sys.exit(1 if r["failed"] else 0)


def cmd_gate(a) -> None:
    root = find_root()
    try:
        inp = json.loads(a.input) if a.input else {}
    except ValueError:
        sys.exit("--input must be JSON")
    v = classify(a.tool, inp, load_policy(root), halted=bool(root and (root / "ultron/guardian/HALT").exists()),
                 tier2_today=tier2_today(root) if root else 0)
    print(json.dumps(v))


# --------------------------------------------------------------------------
# dashboard
# --------------------------------------------------------------------------

AGENTS = [
    ("01", "architect", "Architect", "Designs systems, plans tasks, breaks down goals."),
    ("02", "builder", "Builder", "Writes, runs and tests code."),
    ("03", "researcher", "Researcher", "Finds information, tools and opportunities."),
    ("04", "trader", "Trader", "Regime, setups, trade plans, paper trades."),
    ("05", "creator", "Creator", "Scripts, captions, thumbnails, designs."),
    ("06", "operator", "Operator", "Runs approved workflows across your apps."),
    ("07", "marketer", "Marketer", "Campaigns, calendars, distribution."),
    ("08", "sales", "Sales", "Leads, outreach drafts, pipeline."),
    ("09", "memory-keeper", "Memory", "Remembers runs, results and what works."),
    ("10", "critic", "Critic", "Reviews outputs and scores quality."),
    ("11", "evolver", "Evolver", "Proposes and tests upgrades."),
    ("12", "guardian", "Guardian", "Risk, permissions, control."),
]

DASH_CSS = """
:root{--paper:#f6efe6;--card:#fffaf3;--ink:#141210;--ink2:#5b534a;--line:#1a1714;--hair:#d9cdbd;
--orange:#f2541b;--orange-ink:#b83a0c;--good:#1f7a3d;--warn:#9a6700;--bad:#b42318;--dark:#141210;--dark-ink:#f6efe6}
@media (prefers-color-scheme:dark){:root{--paper:#141210;--card:#1e1b18;--ink:#f6efe6;--ink2:#b3a797;--line:#f6efe6;
--hair:#3a342d;--orange:#ff6a33;--orange-ink:#ff8a5c;--good:#5bd08a;--warn:#f0b849;--bad:#ff7b6b;--dark:#f6efe6;--dark-ink:#141210}}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);
font:15px/1.45 ui-monospace,"SF Mono",Menlo,Consolas,"Liberation Mono",monospace}
.wrap{max-width:1180px;margin:0 auto;padding:20px 20px 48px}
h1,h2,.disp{font-family:"Arial Narrow","Helvetica Neue Condensed","Roboto Condensed",Impact,"Helvetica Neue",Arial,sans-serif;
font-weight:800;letter-spacing:.01em;text-transform:uppercase;margin:0}
.bar{display:flex;flex-wrap:wrap;border:2px solid var(--line);border-radius:10px;overflow:hidden}
.bar div{flex:1 1 160px;padding:8px 14px;border-right:1px solid var(--hair);font-weight:700;letter-spacing:.06em;font-size:13px}
.bar div:last-child{border-right:0}.bar b{color:var(--orange-ink)}
.hero{display:flex;flex-wrap:wrap;gap:20px;align-items:flex-end;margin:22px 0 18px}
h1{font-size:clamp(34px,6vw,64px);line-height:.95}
h1 span{background:var(--orange);color:#141210;padding:0 .18em;display:inline-block;transform:skew(-8deg)}
h1 span i{display:inline-block;transform:skew(8deg);font-style:italic}
.tag{color:var(--ink2);letter-spacing:.12em;font-size:13px;font-weight:700}
.halt{background:var(--bad);color:#fff;padding:12px 16px;border-radius:10px;font-weight:700;margin:14px 0}
.note{border:2px dashed var(--orange);padding:10px 14px;border-radius:10px;margin:14px 0}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin:14px 0 26px}
.tile{background:var(--card);border:2px solid var(--line);border-radius:12px;padding:12px 14px}
.tile .k{font-size:12px;letter-spacing:.1em;color:var(--ink2);font-weight:700;text-transform:uppercase}
.tile .v{font-family:"Arial Narrow","Roboto Condensed",Impact,Arial,sans-serif;font-weight:800;font-size:38px;line-height:1.1}
.tile .s{font-size:12px;color:var(--ink2)}
h2{font-size:22px;background:var(--dark);color:var(--dark-ink);display:inline-block;padding:4px 12px;border-radius:8px;margin:22px 0 10px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:10px}
.agent{background:var(--card);border:2px solid var(--line);border-radius:12px;padding:10px 12px;display:grid;grid-template-columns:auto 1fr;gap:4px 10px}
.agent .n{background:var(--orange);color:#141210;font-weight:800;border-radius:6px;padding:1px 7px;align-self:start}
.agent .t{font-family:"Arial Narrow","Roboto Condensed",Impact,Arial,sans-serif;font-weight:800;font-size:20px;text-transform:uppercase}
.agent .d{grid-column:2;color:var(--ink2);font-size:13px}.agent .m{grid-column:2;font-size:13px;font-weight:700}
table{width:100%;border-collapse:collapse;background:var(--card);border:2px solid var(--line);border-radius:12px;overflow:hidden;display:table}
.scroll{overflow-x:auto}th,td{text-align:left;padding:8px 12px;border-bottom:1px solid var(--hair);vertical-align:top;font-size:13.5px}
th{font-size:12px;letter-spacing:.1em;text-transform:uppercase;color:var(--ink2)}tr:last-child td{border-bottom:0}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}
.pill{display:inline-block;border:1.5px solid currentColor;border-radius:999px;padding:0 8px;font-size:12px;font-weight:700;white-space:nowrap}
.good{color:var(--good)}.warn{color:var(--warn)}.bad{color:var(--bad)}.muted{color:var(--ink2)}
.cols{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:18px}
.empty{color:var(--ink2);padding:14px;border:2px dashed var(--hair);border-radius:12px}
footer{margin-top:30px;color:var(--ink2);font-size:12.5px;border-top:1px solid var(--hair);padding-top:12px}
"""


def _e(x) -> str:
    return html.escape(str(x if x is not None else "—"))


def _table(headers, rows, empty):
    if not rows:
        return f'<div class="empty">{_e(empty)}</div>'
    th = "".join(f'<th class="{"num" if h.endswith("#") else ""}">{_e(h.rstrip("#"))}</th>' for h in headers)
    body = ""
    for r in rows:
        body += "<tr>" + "".join(
            f'<td class="{"num" if headers[i].endswith("#") else ""}">{c}</td>' for i, c in enumerate(r)) + "</tr>"
    return f'<div class="scroll"><table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>'


def _score_pill(s):
    if not isinstance(s, (int, float)):
        return '<span class="muted">—</span>'
    cls, word = ("good", "✓ pass") if s >= 8 else ("warn", "△ fair") if s >= 6 else ("bad", "✕ weak")
    return f'<span class="pill {cls}">{word} · {s:g}/10</span>'


def build_dashboard(root: Path) -> str:
    s = status(root)
    m = s["metrics"]
    tiles = [
        ("Runs recorded", m["runs"], "in the run index"),
        ("Average Critic score", f"{m['avg_score']:g}/10" if m["avg_score"] is not None else "—", "across recorded runs"),
        ("Waiting for you", len(s["approvals"]), "in the approval queue"),
        ("Open items", len(s["open_items"]), f"{sum(1 for i in s['open_items'] if i['overdue'])} overdue"),
        ("Tier 2 today", f"{m['tier2_today']}/{s['limits']['tier2_actions_per_day']}", "actions you approved that ran"),
        ("Blocked by Guardian", m["blocked"], f"{m['asked']} more asked first"),
    ]
    tiles_html = "".join(f'<div class="tile"><div class="k">{_e(k)}</div><div class="v">{_e(v)}</div><div class="s">{_e(sub)}</div></div>'
                         for k, v, sub in tiles)
    agents_html = ""
    for num, key, title, desc in AGENTS:
        a = m["per_agent"].get(key)
        line = (f"{a['runs']} run{'s' if a['runs'] != 1 else ''} · avg {a['avg_score'] if a['avg_score'] is not None else '—'}/10"
                if a else "no runs yet")
        agents_html += (f'<div class="agent"><div class="n">{num}</div><div class="t">{_e(title)}</div>'
                        f'<div class="d">{_e(desc)}</div><div class="m">{_e(line)}</div></div>')
    approvals = _table(["ID", "Agent", "Action", "Target", "What", "Cost"],
                       [[_e(i["id"]), _e(i["agent"]), _e(i["action"]), _e(i["target"] or "—"), _e(i["title"]), _e(i.get("cost") or "—")]
                        for i in s["approvals"]], "Nothing is waiting for approval.")
    runs = _table(["Date", "Objective", "Agents", "Status", "Score"],
                  [[_e(r.get("date")), _e(r.get("objective", "")[:110]), _e(", ".join(r.get("agents", []))),
                    f'<span class="pill {"bad" if r.get("status") == "failed" else "good" if r.get("status") == "done" else "warn"}">'
                    f'{"✕" if r.get("status") == "failed" else "✓" if r.get("status") == "done" else "△"} {_e(r.get("status"))}</span>',
                    _score_pill(r.get("score"))] for r in s["recent_runs"]],
                  "No runs recorded yet. Run /ultron <objective>.")
    items = _table(["Open item", "Due"],
                   [[_e(i["text"]), (f'<span class="pill bad">! overdue · {_e(i["due"])}</span>' if i["overdue"] else _e(i["due"] or "—"))]
                    for i in s["open_items"][:12]], "No open items.")
    lessons = _table(["Latest lessons"], [[_e(l)] for l in s["lessons"]], "No lessons recorded yet.")
    props = _table(["Proposal", "Status"], [[_e(p["title"]), _e(p["status"])] for p in s["proposals"]],
                   "No upgrade proposals waiting. Run /ultron-evolve after a few runs.")
    p = s["paper"]
    paper = _table(["Closed#", "Open#", "Win rate#", "Net P&L#", "Profit factor#", "Expectancy#", "Max drawdown#"],
                   [[_e(p["closed"]), _e(p["open"]), _e(f"{p['win_rate']}%" if p["win_rate"] is not None else "—"),
                     _e(f"${p['net_pnl']:,.2f}"), _e(p["profit_factor"]), _e(f"{p['expectancy_R']}R" if p["expectancy_R"] is not None else "—"),
                     _e(f"${p['max_drawdown']:,.2f}")]] if (p["closed"] or p["open"]) else [],
                   "No paper trades yet.")
    audit = _table(["When (UTC)", "Event", "Tier#", "Tool", "Detail"],
                   [[_e(r.get("ts", "")[:16].replace("T", " ")),
                     f'<span class="pill {"bad" if r.get("decision") == "deny" else "warn" if r.get("decision") == "ask" else "good"}">'
                     f'{"✕ blocked" if r.get("decision") == "deny" else "? asked" if r.get("decision") == "ask" else "✓ ran"}</span>',
                     _e(r.get("tier")), _e(str(r.get("tool", "")).replace("mcp__", "")), _e(r.get("summary", ""))]
                    for r in s["audit_tail"]], "The Guardian has not gated anything yet.")
    halt = f'<div class="halt">‼ HALTED · {_e(s["halt_reason"])} · delete ultron/guardian/HALT to resume</div>' if s["halted"] else ""
    blank = '<div class="note">The profile is still the blank template. Fill in <b>ultron/memory/profile.md</b> so every agent knows the business.</div>' if s["profile_blank"] else ""
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Ultron command center</title><style>{DASH_CSS}</style></head><body><div class="wrap">
<div class="bar"><div>PROJECT: <b>ULTRON</b></div><div>CORE: <b>CLAUDE CODE</b></div><div>SYSTEM: <b>12 AI AGENTS</b></div><div>VERSION: <b>{_e(s['version'])}</b></div></div>
<div class="hero"><div><h1>Command <span><i>center.</i></span></h1><div class="tag">/// ONE OBJECTIVE. TWELVE AGENTS. YOU APPROVE WHAT LEAVES. ///</div></div></div>
{halt}{blank}
<div class="tiles">{tiles_html}</div>
<h2>Needs you</h2>{approvals}
<h2>The 12 agents</h2><div class="grid">{agents_html}</div>
<h2>Recent runs</h2>{runs}
<div class="cols"><div><h2>Open items</h2>{items}</div><div><h2>Memory</h2>{lessons}</div></div>
<div class="cols"><div><h2>Improvement loop</h2>{props}</div><div><h2>Paper desk · simulated</h2>{paper}
<div class="muted" style="margin-top:6px;font-size:12.5px">{_e(p['sample_note'] or 'Simulated trades only. No orders are ever placed.')}</div></div></div>
<h2>Guardian ledger</h2>{audit}
<footer>Built {_e(s['generated'])} from the files in ultron/ by <b>ultron.py dashboard</b>. Every number on this page is read from this project; nothing is estimated. Research and education only, not financial advice.</footer>
</div></body></html>
"""


def cmd_dashboard(a) -> None:
    root = need_root()
    out = root / "ultron" / "dashboard" / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build_dashboard(root))
    print(f"Dashboard written: {out.relative_to(root)}")


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="ultron.py", description="Ultron engine")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("init", help="create the ultron/ scaffold (never overwrites)")
    p.add_argument("--dir", default=".")
    p.add_argument("--upgrade", action="store_true", help="refresh ultron/bin/ultron.py from the plugin")
    p.set_defaults(fn=cmd_init)

    p = sub.add_parser("status"); p.add_argument("--json", action="store_true"); p.set_defaults(fn=cmd_status)
    p = sub.add_parser("recall"); p.add_argument("query", nargs="+"); p.add_argument("-k", type=int, default=8)
    p.add_argument("--json", action="store_true"); p.set_defaults(fn=cmd_recall)

    p = sub.add_parser("run-log", help="record one run in the index")
    p.add_argument("--slug", required=True); p.add_argument("--objective", required=True)
    p.add_argument("--status", choices=["done", "partial", "failed"], required=True)
    p.add_argument("--score", type=float); p.add_argument("--agents", default="")
    p.add_argument("--agent-score", action="append", metavar="NAME=N")
    p.add_argument("--revisions", type=int, default=0); p.add_argument("--minutes", type=float)
    p.add_argument("--department", default=""); p.add_argument("--notes", default="")
    p.set_defaults(fn=cmd_run_log)

    p = sub.add_parser("metrics"); p.add_argument("--json", action="store_true"); p.set_defaults(fn=cmd_metrics)

    p = sub.add_parser("queue", help="approval queue"); qs = p.add_subparsers(dest="qcmd", required=True)
    q = qs.add_parser("add"); q.add_argument("--title", required=True); q.add_argument("--agent", required=True)
    q.add_argument("--action", required=True, help="e.g. send email, schedule post, create invoice")
    q.add_argument("--target", default=""); q.add_argument("--file", default=""); q.add_argument("--cost", default="")
    q.add_argument("--why", default="")
    q = qs.add_parser("list"); q.add_argument("--json", action="store_true")
    q = qs.add_parser("resolve"); q.add_argument("id"); q.add_argument("outcome", choices=["approved", "rejected", "done"])
    q.add_argument("--note", default="")
    p.set_defaults(fn=cmd_queue)

    p = sub.add_parser("size", help="position size from account, risk and stop")
    p.add_argument("--account", type=float, required=True); p.add_argument("--risk-pct", type=float, default=1.0)
    p.add_argument("--entry", type=float, required=True); p.add_argument("--stop", type=float, required=True)
    p.add_argument("--regime", choices=list(REGIME_MULT), default="on"); p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_size)

    p = sub.add_parser("paper", help="simulated trades; never places orders"); ps = p.add_subparsers(dest="pcmd", required=True)
    q = ps.add_parser("open"); q.add_argument("--ticker", required=True); q.add_argument("--entry", type=float, required=True)
    q.add_argument("--stop", type=float, required=True); q.add_argument("--shares", type=int, required=True)
    q.add_argument("--asof", required=True, help="date/time of the live quote used"); q.add_argument("--source", required=True, help="data provider")
    q.add_argument("--setup"); q.add_argument("--grade"); q.add_argument("--target", type=float)
    q = ps.add_parser("close"); q.add_argument("id"); q.add_argument("--exit", type=float, required=True)
    q.add_argument("--asof", required=True); q.add_argument("--reason")
    q = ps.add_parser("list"); q.add_argument("--json", action="store_true")
    q = ps.add_parser("stats"); q.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_paper)

    p = sub.add_parser("halt", help="kill switch: block everything but reading"); p.add_argument("--reason"); p.set_defaults(fn=cmd_halt)
    p = sub.add_parser("eval", help="run the deterministic eval suite"); p.add_argument("--plugin"); p.add_argument("--json", action="store_true")
    p.add_argument("-v", "--verbose", action="store_true"); p.set_defaults(fn=cmd_eval)
    p = sub.add_parser("gate", help="classify one tool call"); p.add_argument("--tool", required=True); p.add_argument("--input")
    p.set_defaults(fn=cmd_gate)
    p = sub.add_parser("dashboard"); p.set_defaults(fn=cmd_dashboard)
    p = sub.add_parser("version"); p.set_defaults(fn=lambda a: print(VERSION))

    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
