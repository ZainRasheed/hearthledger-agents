"""The Postman gate against a fake hearthledger CLI (synthetic outputs only)."""

import pathlib
import unittest

from tests.fakecli import GateCase, hermes_wakes

GATE = pathlib.Path(__file__).resolve().parents[1] / "profiles/bank-postman/scripts/postman_gate.py"
QUIET = {"sources": 1, "messages_matched": 2, "already_seen": 1, "new_statements": ["st_1"],
         "duplicates": 0, "problems": []}


class Decisions(GateCase):
    GATE = GATE

    def test_new_statements_are_silent_with_counts(self):
        out, summary = self.run_gate(self.fake_cli({"fetch": (0, QUIET)}))
        self.assertFalse(hermes_wakes(out))
        self.assertEqual(summary["fetch"], {"sources": 1, "new": 1, "duplicates": 0, "already_seen": 1})

    def test_no_sources_is_silent(self):
        out, _ = self.run_gate(self.fake_cli({"fetch": (0, {**QUIET, "sources": 0, "new_statements": []})}))
        self.assertFalse(hermes_wakes(out))

    def test_problems_wake_with_them(self):
        res = {**QUIET, "problems": [{"source_id": "src_1", "email_date": "2026-11-02",
                                      "problem": "zip is password-protected"}]}
        out, summary = self.run_gate(self.fake_cli({"fetch": (2, res)}))
        self.assertTrue(hermes_wakes(out))
        self.assertEqual(summary["problems"], res["problems"])

    def test_login_error_wakes(self):
        err = {"error": "MailboxError: mailbox login failed. Check the app password in keychain entry 'x'"}
        out, summary = self.run_gate(self.fake_cli({"fetch": (1, err)}))
        self.assertTrue(hermes_wakes(out))
        self.assertIn("login failed", summary["problems"][0]["error"])

    def test_unexpected_exit_and_missing_cli_wake(self):
        out, _ = self.run_gate(self.fake_cli({"fetch": (137, None)}))
        self.assertTrue(hermes_wakes(out))
        out, _ = self.run_gate("/nonexistent/hearthledger")
        self.assertTrue(hermes_wakes(out))

    def test_stderr_text_never_reaches_the_agent(self):
        # stderr may quote email content (a zip member name, a header); the agent only gets the exit code
        out, summary = self.run_gate(self.fake_cli({"fetch": (1, None)}))
        self.assertTrue(hermes_wakes(out))
        self.assertNotIn("boom", out)
        self.assertIn("exited 1", summary["problems"][0]["error"])

    def test_runs_fetch_as_the_postman(self):
        self.run_gate(self.fake_cli({"fetch": (0, QUIET)}))
        self.assertEqual(self.log.read_text().splitlines(), ["fetch bank-postman"])


if __name__ == "__main__":
    unittest.main()
