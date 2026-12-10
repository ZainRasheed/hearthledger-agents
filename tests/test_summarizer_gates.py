"""The Summarizer's gates against a fake hearthledger CLI and a fake `hermes send` (synthetic only)."""

import pathlib
import unittest

from tests.fakecli import GateCase, hermes_wakes

ROOT = pathlib.Path(__file__).resolve().parents[1] / "profiles/bank-summarizer/scripts"
USERS = {"users": [{"user_id": "u_1", "display_name": "Asha Test"}]}
BATCH = {"batch_id": "q_abc123", "user_id": "u_1", "whatsapp_ref": None,
         "text": "HearthLedger has 1 question for Asha (ref q_abc123):\n1. ...", "items": [{"item": 1}]}


class TagGate(GateCase):
    GATE = ROOT / "summarizer_tag_gate.py"

    def test_rows_left_wake_the_model_with_counts(self):
        out, summary = self.run_gate(self.fake_cli({"tag": (2, {"rule": 3, "history": 4, "left": 40})}))
        self.assertTrue(hermes_wakes(out))
        self.assertEqual(summary["tag"], {"rule": 3, "history": 4, "left": 40})

    def test_nothing_left_is_silent(self):
        out, _ = self.run_gate(self.fake_cli({"tag": (0, {"rule": 1, "history": 0, "left": 0})}))
        self.assertFalse(hermes_wakes(out))

    def test_errors_wake_without_stderr_text(self):
        out, summary = self.run_gate(self.fake_cli({"tag": (1, None)}))
        self.assertTrue(hermes_wakes(out))
        self.assertNotIn("boom", out)

    def test_runs_as_the_summarizer(self):
        self.run_gate(self.fake_cli({"tag": (0, {"rule": 0, "history": 0, "left": 0})}))
        self.assertEqual(self.log.read_text().splitlines(), ["tag auto bank-summarizer"])


class AskGate(GateCase):
    GATE = ROOT / "summarizer_ask_gate.py"
    TO = "whatsapp:120363000000000000@g.us"  # gitleaks:allow (synthetic group id)

    def run_gate(self, cli, env_extra=None):
        env = {"HEARTHLEDGER_GROUP": "g_a1b2c3", **(env_extra or {})}
        return super().run_gate(cli, env)

    def test_expires_stale_questions_then_composes_for_the_group(self):
        hermes = self.fake_hermes()
        self.run_gate(self.fake_cli({"user": (0, USERS), "ask compose": (0, BATCH), "ask expire": (0, {"expired": 2})}),
                      {"HERMES_BIN": hermes, "HEARTHLEDGER_WHATSAPP_TO": self.TO})
        log = self.log.read_text().splitlines()
        self.assertEqual(log[0], "ask expire --days 7 bank-summarizer")
        self.assertIn("ask compose --user u_1 --group g_a1b2c3 bank-summarizer", log)

    def test_a_direct_chat_target_is_refused(self):
        out, summary = self.run_gate(self.fake_cli({"user": (0, USERS), "ask compose": (0, BATCH)}),
                                     {"HEARTHLEDGER_WHATSAPP_TO": "whatsapp:+15551234567"})  # gitleaks:allow (synthetic)
        self.assertTrue(hermes_wakes(out))

    def test_group_is_required_with_a_target(self):
        out, summary = self.run_gate(self.fake_cli({"user": (0, USERS), "ask compose": (0, BATCH)}),
                                     {"HEARTHLEDGER_WHATSAPP_TO": self.TO, "HEARTHLEDGER_GROUP": None})
        self.assertTrue(hermes_wakes(out))
        self.assertIn("HEARTHLEDGER_GROUP", summary["problems"][0]["error"])

    def test_batch_is_sent_as_is_and_the_agent_stays_asleep(self):
        hermes = self.fake_hermes()
        out, summary = self.run_gate(self.fake_cli({"user": (0, USERS), "ask compose": (0, BATCH),
                                                    "ask expire": (0, {"expired": 0})}),
                                     {"HERMES_BIN": hermes, "HEARTHLEDGER_WHATSAPP_TO": self.TO})
        self.assertFalse(hermes_wakes(out))
        [sent] = self.sends()
        self.assertEqual(sent["argv"][:3], ["send", "--to", self.TO])
        self.assertEqual(sent["stdin"], BATCH["text"])
        self.assertEqual(summary["sent"], [{"batch_id": "q_abc123", "items": 1}])
        self.assertNotIn("Asha", out)

    def test_nothing_to_ask_sends_nothing(self):
        hermes = self.fake_hermes()
        out, _ = self.run_gate(self.fake_cli({"user": (0, USERS), "ask compose": (0, {"batch_id": None}),
                                              "ask expire": (0, {"expired": 0})}),
                               {"HERMES_BIN": hermes, "HEARTHLEDGER_WHATSAPP_TO": self.TO})
        self.assertFalse(hermes_wakes(out))
        self.assertEqual(self.sends(), [])

    def test_failed_send_cancels_the_batch_and_wakes(self):
        hermes = self.fake_hermes(code=1)
        cli = self.fake_cli({"user": (0, USERS), "ask compose": (0, BATCH), "ask cancel": (0, {"cancelled": 1}),
                             "ask expire": (0, {"expired": 0})})
        out, summary = self.run_gate(cli, {"HERMES_BIN": hermes, "HEARTHLEDGER_WHATSAPP_TO": self.TO})
        self.assertTrue(hermes_wakes(out))
        self.assertIn("ask cancel q_abc123 bank-summarizer", self.log.read_text().splitlines())
        self.assertIn("send", summary["problems"][0]["step"])

    def test_without_a_target_nothing_is_composed(self):
        out, summary = self.run_gate(self.fake_cli({"user": (0, USERS), "ask compose": (0, BATCH)}),
                                     {"HEARTHLEDGER_WHATSAPP_TO": None})
        self.assertFalse(hermes_wakes(out))
        self.assertEqual(summary["whatsapp"], "not configured")
        self.assertEqual(self.log.read_text().splitlines() if self.log.exists() else [], [])

    def test_target_must_look_like_a_whatsapp_target(self):
        out, summary = self.run_gate(self.fake_cli({"user": (0, USERS), "ask compose": (0, BATCH)}),
                                     {"HEARTHLEDGER_WHATSAPP_TO": "telegram:-100123; rm -rf /"})
        self.assertTrue(hermes_wakes(out))
        self.assertFalse(self.log.exists() and "ask compose" in self.log.read_text())


if __name__ == "__main__":
    unittest.main()
