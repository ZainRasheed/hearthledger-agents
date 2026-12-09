"""The Blacksmith gate against a fake hearthledger CLI (synthetic outputs only)."""

import importlib.util
import json
import os
import pathlib
import stat
import subprocess
import sys
import tempfile
import unittest

GATE = pathlib.Path(__file__).resolve().parents[1] / "profiles/bank-blacksmith/scripts/blacksmith_gate.py"


def hermes_wakes(stdout):
    """Hermes' own rule (cron/scheduler_prompt.py): skip only if the last non-empty line is
    JSON with wakeAgent false."""
    lines = [l for l in stdout.splitlines() if l.strip()]
    if not lines:
        return True
    try:
        gate = json.loads(lines[-1])
    except ValueError:
        return True
    return not isinstance(gate, dict) or gate.get("wakeAgent", True) is not False


class GateCase(unittest.TestCase):
    def fake_cli(self, parse_code, parse_out, link_code=0, link_out=None, listed=None):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        responses = {"parse": (parse_code, parse_out), "link": (link_code, link_out or {"confirmed": 0, "proposed": 0}),
                     "statement": (0, {"statements": listed or []})}
        script = pathlib.Path(tmp.name) / "hearthledger"
        script.write_text(
            "#!" + sys.executable + "\n"
            "import json, os, sys\n"
            f"R = json.loads({json.dumps(json.dumps({k: [c, o] for k, (c, o) in responses.items()}))})\n"
            "cmd = sys.argv[2]\n"
            "open(os.environ['GATE_LOG'], 'a').write(cmd + ' ' + os.environ.get('HEARTHLEDGER_ACTOR', '') + '\\n')\n"
            "code, out = R[cmd]\n"
            "if out is not None: print(json.dumps(out))\n"
            "if code not in (0, 2): print('boom: database is locked', file=sys.stderr)\n"
            "sys.exit(code)\n")
        script.chmod(script.stat().st_mode | stat.S_IEXEC)
        self.log = pathlib.Path(tmp.name) / "log"
        return str(script)

    def run_gate(self, cli):
        env = {**os.environ, "HEARTHLEDGER_BIN": cli, "GATE_LOG": str(self.log)}
        p = subprocess.run([sys.executable, str(GATE)], capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(p.returncode, 0, p.stderr)
        return p.stdout, json.loads(p.stdout.splitlines()[0])


class Decisions(GateCase):
    def test_all_parsed_is_silent(self):
        cli = self.fake_cli(0, {"results": [{"statement_id": "st_1", "status": "parsed", "inserted": 3}],
                                "parsed": 1, "failed": 0, "inserted": 3})
        out, summary = self.run_gate(cli)
        self.assertFalse(hermes_wakes(out))
        self.assertEqual(summary["parse"], {"parsed": 1, "failed": 0, "inserted": 3})

    def test_nothing_to_do_is_silent(self):
        out, _ = self.run_gate(self.fake_cli(0, {"results": [], "parsed": 0, "failed": 0, "inserted": 0}))
        self.assertFalse(hermes_wakes(out))

    def test_unbalanced_statement_wakes_with_its_detail(self):
        cli = self.fake_cli(2, {"results": [{"statement_id": "st_2", "status": "unbalanced", "inserted": 0,
                                             "detail": "row 4 (2026-10-02): expected balance 1.00"}],
                                "parsed": 0, "failed": 1, "inserted": 0})
        out, summary = self.run_gate(cli)
        self.assertTrue(hermes_wakes(out))
        self.assertEqual(summary["problems"], [{"step": "parse", "statement_id": "st_2", "status": "unbalanced",
                                                "detail": "row 4 (2026-10-02): expected balance 1.00"}])

    def test_cli_error_wakes_with_last_stderr_line(self):
        out, summary = self.run_gate(self.fake_cli(1, None))
        self.assertTrue(hermes_wakes(out))
        self.assertEqual(summary["problems"][0], {"step": "parse", "error": "boom: database is locked"})

    def test_proposed_links_do_not_wake_the_blacksmith(self):
        cli = self.fake_cli(0, {"results": [], "parsed": 0, "failed": 0, "inserted": 0},
                            link_code=2, link_out={"confirmed": 1, "proposed": 2})
        out, summary = self.run_gate(cli)
        self.assertFalse(hermes_wakes(out))
        self.assertEqual(summary["link"], {"confirmed": 1, "proposed": 2})

    def test_missing_cli_wakes_instead_of_crashing(self):
        self.log = pathlib.Path(tempfile.mkdtemp()) / "log"
        out, summary = self.run_gate("/nonexistent/hearthledger")
        self.assertTrue(hermes_wakes(out))
        self.assertIn("could not run", summary["problems"][0]["error"])

    def test_runs_parse_then_link_as_the_blacksmith(self):
        cli = self.fake_cli(0, {"results": [], "parsed": 0, "failed": 0, "inserted": 0})
        self.run_gate(cli)
        self.assertEqual(self.log.read_text().split("\n")[:3],
                         ["parse bank-blacksmith", "link bank-blacksmith", "statement bank-blacksmith"])

    def test_any_unexpected_exit_code_wakes(self):
        for code in (2, 127, 137):
            with self.subTest(code=code):
                out, summary = self.run_gate(self.fake_cli(code, None))
                self.assertTrue(hermes_wakes(out))
                self.assertEqual(summary["problems"][0]["step"], "parse")

    def test_non_object_json_wakes_instead_of_crashing(self):
        out, summary = self.run_gate(self.fake_cli(0, [1]))
        self.assertTrue(hermes_wakes(out))

    def test_statements_still_failed_from_earlier_runs_keep_waking(self):
        cli = self.fake_cli(0, {"results": [], "parsed": 0, "failed": 0, "inserted": 0},
                            listed=[{"statement_id": "st_old", "status": "unbalanced", "status_detail": "row 3"},
                                    {"statement_id": "st_ok", "status": "parsed", "status_detail": None}])
        out, summary = self.run_gate(cli)
        self.assertTrue(hermes_wakes(out))
        self.assertEqual(summary["problems"], [{"step": "outstanding", "statement_id": "st_old",
                                                "status": "unbalanced", "detail": "row 3"}])


if __name__ == "__main__":
    unittest.main()
