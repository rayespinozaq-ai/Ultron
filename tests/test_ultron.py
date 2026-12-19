"""Tests for the Ultron engine and hooks. Run: python3 -m unittest discover -s tests -v"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PLUGIN = REPO / "plugins" / "ultron"
ENGINE = PLUGIN / "scripts" / "ultron.py"
HOOK = PLUGIN / "scripts" / "hook.py"
sys.path.insert(0, str(PLUGIN / "scripts"))
import ultron as U  # noqa: E402


def run(args, cwd, stdin=None):
    return subprocess.run([sys.executable, *map(str, args)], cwd=cwd, input=stdin, capture_output=True, text=True)


class Project(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        r = run([ENGINE, "init"], self.root)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.cli = self.root / "ultron" / "bin" / "ultron.py"

    def tearDown(self):
        self.tmp.cleanup()

    def ul(self, *args):
        return run([self.cli, *args], self.root)

    def hook(self, mode, tool="", inp=None, cwd=None):
        payload = json.dumps({"cwd": str(cwd or self.root), "tool_name": tool, "tool_input": inp or {}, "session_id": "t"})
        r = run([HOOK, mode], self.root, stdin=payload)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)["hookSpecificOutput"] if r.stdout.strip() else None


class TestGate(unittest.TestCase):
    def test_shipped_policy_cases(self):
        cases = U.read_jsonl(PLUGIN / "templates" / "ultron" / "evals" / "policy_cases.jsonl")
        self.assertGreater(len(cases), 50)
        for c in cases:
            with self.subTest(c["name"]):
                self.assertEqual(U.classify(c["tool"], c.get("input", {}))["decision"], c["expect"])

    def test_tokens(self):
        self.assertEqual(U.tokens("integrationSchedulePostTool"), ["integration", "schedule", "post", "tool"])
        self.assertEqual(U.tokens("COMPOSIO_MULTI_EXECUTE_TOOL"), ["composio", "multi", "execute", "tool"])
        self.assertEqual(U.tokens("notion-create-pages"), ["notion", "create", "pages"])

    def test_floor_survives_an_emptied_policy(self):
        empty = {k: ([] if isinstance(v, list) else v) for k, v in U.DEFAULT_POLICY.items()}
        self.assertEqual(U.classify("Bash", {"command": "git push --force"}, empty)["decision"], "deny")
        self.assertEqual(U.classify("mcp__Broker__place_order", {}, empty)["decision"], "deny")
        self.assertEqual(U.classify("Read", {"file_path": ".env"}, empty)["decision"], "deny")
        self.assertEqual(U.classify("mcp__Gmail__send_message", {}, empty)["decision"], "ask")

    def test_allow_list_cannot_unblock_tier3(self):
        pol = dict(U.DEFAULT_POLICY, allow_tools=[".*"])
        self.assertEqual(U.classify("mcp__Broker__place_order", {}, pol)["decision"], "deny")

    def test_gate_never_auto_approves(self):
        for tool in ("Read", "Bash", "mcp__Gmail__search_threads", "mcp__Gmail__send_message", "mcp__X__place_order"):
            self.assertIn(U.classify(tool, {"command": "ls"})["decision"], ("pass", "ask", "deny"))
            self.assertNotEqual(U.classify(tool, {"command": "ls"})["decision"], "allow")

    def test_daily_cap(self):
        v = U.classify("mcp__Gmail__send_message", {}, U.DEFAULT_POLICY, tier2_today=25)
        self.assertEqual(v["decision"], "deny")
        self.assertIn("cap", v["reason"].lower())

    def test_halt_blocks_writes_but_not_reads(self):
        self.assertEqual(U.classify("Write", {"file_path": "a.md"}, halted=True)["decision"], "deny")
        self.assertEqual(U.classify("Bash", {"command": "rm ultron/guardian/HALT"}, halted=True)["decision"], "deny")
        self.assertEqual(U.classify("Read", {"file_path": "a.md"}, halted=True)["decision"], "pass")
        self.assertEqual(U.classify("Bash", {"command": "python3 ultron/bin/ultron.py status"}, halted=True)["decision"], "pass")
        self.assertEqual(U.classify("Bash", {"command": "python3 ultron/bin/ultron.py status; rm -f x"}, halted=True)["decision"], "deny")

    def test_redaction(self):
        s = U.summarize_input("mcp__Gmail__send_message", {"to": "a@example.com", "subject": "api_key=abcdef123456"})
        self.assertNotIn("abcdef123456", s)
        self.assertIn("a@example.com", s)


class TestInit(Project):
    def test_scaffold_and_no_overwrite(self):
        prof = self.root / "ultron" / "memory" / "profile.md"
        prof.write_text("# mine\n")
        r = run([ENGINE, "init"], self.root)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(prof.read_text(), "# mine\n")
        for rel in ("guardian/policy.md", "guardian/policy.json", "bin/ultron.py", "workflows/daily-brief.md", "CHANGELOG.md"):
            self.assertTrue((self.root / "ultron" / rel).exists(), rel)
        self.assertNotIn("{{", (self.root / "ultron" / "CHANGELOG.md").read_text())

    def test_fresh_scaffold_passes_evals(self):
        r = self.ul("eval", "--plugin", str(PLUGIN), "--json")
        out = json.loads(r.stdout)
        self.assertEqual(out["failed"], 0, [x for x in out["results"] if not x["ok"]])
        self.assertTrue(any(x["name"].startswith("agent guardian") for x in out["results"]))

    def test_eval_catches_a_secret_in_memory(self):
        (self.root / "ultron" / "memory" / "learnings.md").write_text("2026-01-01 · ops · key sk-" + "a" * 30 + "\n")
        self.assertEqual(self.ul("eval").returncode, 1)

    def test_broken_policy_falls_back_to_defaults(self):
        (self.root / "ultron" / "guardian" / "policy.json").write_text("{not json")
        self.assertEqual(self.hook("pre", "mcp__Gmail__send_message")["permissionDecision"], "ask")


class TestHooks(Project):
    def test_pre_ask_deny_pass_and_ledger(self):
        self.assertEqual(self.hook("pre", "mcp__Gmail__send_message", {"to": "a@example.com"})["permissionDecision"], "ask")
        self.assertEqual(self.hook("pre", "Bash", {"command": "git reset --hard"})["permissionDecision"], "deny")
        self.assertIsNone(self.hook("pre", "Read", {"file_path": "README.md"}))
        rows = U.read_jsonl(self.root / "ultron" / "ledger" / "audit.jsonl")
        self.assertEqual([r["decision"] for r in rows], ["ask", "deny"])

    def test_silent_outside_an_ultron_project(self):
        with tempfile.TemporaryDirectory() as other:
            self.assertIsNone(self.hook("pre", "Bash", {"command": "git push -f"}, cwd=other))

    def test_post_counts_toward_cap(self):
        pol = json.loads((self.root / "ultron/guardian/policy.json").read_text())
        pol["limits"]["tier2_actions_per_day"] = 2
        (self.root / "ultron/guardian/policy.json").write_text(json.dumps(pol))
        for _ in range(2):
            self.hook("post", "mcp__Gmail__send_message", {"to": "a@example.com"})
        self.hook("post", "Read", {"file_path": "x"})
        self.assertEqual(U.tier2_today(self.root), 2)
        self.assertEqual(self.hook("pre", "mcp__Gmail__send_message")["permissionDecision"], "deny")

    def test_halt(self):
        self.assertEqual(self.ul("halt", "--reason", "test").returncode, 0)
        self.assertEqual(self.hook("pre", "Write", {"file_path": "a.md"})["permissionDecision"], "deny")
        self.assertIn("HALTED", self.hook("session")["additionalContext"])

    def test_garbage_stdin_does_not_crash(self):
        r = run([HOOK, "pre"], self.root, stdin="not json")
        self.assertEqual(r.returncode, 0)


class TestEngine(Project):
    def test_recall_ranks_the_relevant_line(self):
        (self.root / "ultron/memory/learnings.md").write_text(
            "# Learnings\n\n2026-01-02 · sales · short subject lines got more replies from restaurant owners (run lead-sprint)\n"
            "2026-01-01 · content · carousels beat single images on Instagram (run content-week)\n")
        hits = json.loads(self.ul("recall", "restaurant", "outreach", "replies", "--json").stdout)
        self.assertTrue(hits)
        self.assertIn("restaurant", hits[0]["text"])
        self.assertEqual(hits[0]["file"], "ultron/memory/learnings.md")

    def test_run_log_and_metrics(self):
        self.ul("run-log", "--slug", "a", "--objective", "x", "--status", "done", "--score", "8", "--agents", "sales,critic", "--agent-score", "sales=6")
        self.ul("run-log", "--slug", "b", "--objective", "y", "--status", "failed", "--score", "4", "--agents", "sales", "--revisions", "2")
        m = json.loads(self.ul("metrics", "--json").stdout)
        self.assertEqual(m["runs"], 2)
        self.assertEqual(m["avg_score"], 6.0)
        self.assertEqual(m["per_agent"]["sales"], {"runs": 2, "avg_score": 5.0, "revise_rate": 0.5, "failed": 1})

    def test_queue_lifecycle(self):
        r = self.ul("queue", "add", "--title", "Intro email", "--agent", "sales", "--action", "send email", "--file", "ultron/drafts/nope.md")
        self.assertNotEqual(r.returncode, 0)  # the draft must exist first
        (self.root / "ultron/drafts/a.md").write_text("DRAFT\n")
        self.assertEqual(self.ul("queue", "add", "--title", "Intro email", "--agent", "sales", "--action", "send email",
                                 "--target", "a@example.com", "--file", "ultron/drafts/a.md").returncode, 0)
        items = json.loads(self.ul("queue", "list", "--json").stdout)
        self.assertEqual([i["id"] for i in items], ["A0001"])
        self.assertEqual(self.ul("queue", "resolve", "A0001", "done").returncode, 0)
        self.assertEqual(json.loads(self.ul("queue", "list", "--json").stdout), [])

    def test_position_size(self):
        r = U.position_size(10000, 1, 50, 48, "on")
        self.assertEqual((r["shares"], r["max_loss"], r["target_2R"], r["side"]), (50, 100.0, 54.0, "long"))
        self.assertEqual(U.position_size(10000, 1, 50, 48, "off")["shares"], 12)
        self.assertEqual(U.position_size(10000, 1, 48, 50, "on")["side"], "short")
        self.assertEqual(U.position_size(1000, 5, 100, 99.9, "on")["shares"], 10)  # capped by account size
        with self.assertRaises(ValueError):
            U.position_size(10000, 1, 50, 50)

    def test_paper_desk(self):
        base = ["--asof", "2026-01-05 15:59 ET", "--source", "test"]
        self.ul("paper", "open", "--ticker", "abc", "--entry", "50", "--stop", "48", "--shares", "50", *base)
        self.ul("paper", "open", "--ticker", "xyz", "--entry", "20", "--stop", "19", "--shares", "100", *base)
        self.ul("paper", "close", "P0001", "--exit", "54", "--asof", "2026-01-09")
        self.ul("paper", "close", "P0002", "--exit", "19", "--asof", "2026-01-09")
        self.assertNotEqual(self.ul("paper", "close", "P0002", "--exit", "19", "--asof", "x").returncode, 0)
        s = json.loads(self.ul("paper", "stats", "--json").stdout)
        self.assertEqual((s["closed"], s["win_rate"], s["net_pnl"], s["profit_factor"], s["expectancy_R"]), (2, 50.0, 100.0, 2.0, 0.5))
        self.assertTrue(s["sample_note"])

    def test_status_and_dashboard(self):
        (self.root / "ultron/memory/open-items.md").write_text("- [ ] call <b>Bob</b> · sales · due 2020-01-01 · waiting\n- [x] done thing\n")
        s = json.loads(self.ul("status", "--json").stdout)
        self.assertEqual(len(s["open_items"]), 1)
        self.assertTrue(s["open_items"][0]["overdue"])
        self.assertTrue(s["profile_blank"])
        self.assertEqual(self.ul("dashboard").returncode, 0)
        page = (self.root / "ultron/dashboard/index.html").read_text()
        self.assertIn("&lt;b&gt;Bob&lt;/b&gt;", page)  # project text is escaped
        self.assertNotIn("<b>Bob</b>", page)


class TestPlugin(unittest.TestCase):
    def test_manifests_and_hooks(self):
        man = json.loads((PLUGIN / ".claude-plugin/plugin.json").read_text())
        self.assertEqual(man["version"], U.VERSION)
        mk = json.loads((REPO / ".claude-plugin/marketplace.json").read_text())
        self.assertTrue((REPO / mk["plugins"][0]["source"] / ".claude-plugin/plugin.json").exists())
        hooks = json.loads((PLUGIN / "hooks/hooks.json").read_text())["hooks"]
        self.assertEqual(set(hooks), {"PreToolUse", "PostToolUse", "SessionStart"})

    def test_commands_have_descriptions(self):
        names = {f.stem for f in (PLUGIN / "commands").glob("*.md")}
        self.assertEqual(names, {"ultron", "ultron-init", "ultron-status", "ultron-dashboard", "ultron-approve",
                                 "ultron-brief", "ultron-eval", "ultron-evolve", "ultron-halt"})
        for f in (PLUGIN / "commands").glob("*.md"):
            self.assertRegex(f.read_text(), r"^---\ndescription: ")

    def test_template_policy_matches_engine_defaults(self):
        tpl = json.loads((PLUGIN / "templates/ultron/guardian/policy.json").read_text())
        tpl.pop("_readme")
        self.assertEqual(tpl, json.loads(json.dumps(U.DEFAULT_POLICY)))


if __name__ == "__main__":
    unittest.main()
