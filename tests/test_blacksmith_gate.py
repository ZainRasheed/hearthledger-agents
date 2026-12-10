"""The Blacksmith gate against a fake hearthledger CLI (synthetic outputs only)."""

import pathlib
import unittest

from tests.fakecli import GateCase, hermes_wakes

GATE = pathlib.Path(__file__).resolve().parents[1] / "profiles/bank-blacksmith/scripts/blacksmith_gate.py"


class BlacksmithGate(GateCase):
    GATE = GATE

    def fake_blacksmith(self, parse_code, parse_out, link_code=0, link_out=None, listed=None):
        return self.fake_cli({"parse": (parse_code, parse_out),
                              "link": (link_code, link_out or {"confirmed": 0, "proposed": 0}),
                              "statement": (0, {"statements": listed or []})})


class Decisions(BlacksmithGate):
    def test_all_parsed_is_silent(self):
        cli = self.fake_blacksmith(0, {"results": [{"statement_id": "st_1", "status": "parsed", "inserted": 3}],
                                "parsed": 1, "failed": 0, "inserted": 3})
        out, summary = self.run_gate(cli)
        self.assertFalse(hermes_wakes(out))
        self.assertEqual(summary["parse"], {"parsed": 1, "failed": 0, "inserted": 3})

    def test_nothing_to_do_is_silent(self):
        out, _ = self.run_gate(self.fake_blacksmith(0, {"results": [], "parsed": 0, "failed": 0, "inserted": 0}))
        self.assertFalse(hermes_wakes(out))

    def test_unbalanced_statement_wakes_with_its_detail(self):
        cli = self.fake_blacksmith(2, {"results": [{"statement_id": "st_2", "status": "unbalanced", "inserted": 0,
                                             "detail": "row 4 (2026-10-02): expected balance 1.00"}],
                                "parsed": 0, "failed": 1, "inserted": 0})
        out, summary = self.run_gate(cli)
        self.assertTrue(hermes_wakes(out))
        self.assertEqual(summary["problems"], [{"step": "parse", "statement_id": "st_2", "status": "unbalanced",
                                                "detail": "row 4 (2026-10-02): expected balance 1.00"}])

    def test_cli_error_wakes_with_last_stderr_line(self):
        out, summary = self.run_gate(self.fake_blacksmith(1, None))
        self.assertTrue(hermes_wakes(out))
        self.assertEqual(summary["problems"][0], {"step": "parse", "error": "boom: database is locked"})

    def test_proposed_links_do_not_wake_the_blacksmith(self):
        cli = self.fake_blacksmith(0, {"results": [], "parsed": 0, "failed": 0, "inserted": 0},
                            link_code=2, link_out={"confirmed": 1, "proposed": 2})
        out, summary = self.run_gate(cli)
        self.assertFalse(hermes_wakes(out))
        self.assertEqual(summary["link"], {"confirmed": 1, "proposed": 2})

    def test_missing_cli_wakes_instead_of_crashing(self):
        out, summary = self.run_gate("/nonexistent/hearthledger")
        self.assertTrue(hermes_wakes(out))
        self.assertIn("could not run", summary["problems"][0]["error"])

    def test_runs_parse_then_link_as_the_blacksmith(self):
        cli = self.fake_blacksmith(0, {"results": [], "parsed": 0, "failed": 0, "inserted": 0})
        self.run_gate(cli)
        self.assertEqual(self.log.read_text().split("\n")[:3],
                         ["parse bank-blacksmith", "link bank-blacksmith", "statement list bank-blacksmith"])

    def test_any_unexpected_exit_code_wakes(self):
        for code in (2, 127, 137):
            with self.subTest(code=code):
                out, summary = self.run_gate(self.fake_blacksmith(code, None))
                self.assertTrue(hermes_wakes(out))
                self.assertEqual(summary["problems"][0]["step"], "parse")

    def test_non_object_json_wakes_instead_of_crashing(self):
        out, summary = self.run_gate(self.fake_blacksmith(0, [1]))
        self.assertTrue(hermes_wakes(out))

    def test_statements_still_failed_from_earlier_runs_keep_waking(self):
        cli = self.fake_blacksmith(0, {"results": [], "parsed": 0, "failed": 0, "inserted": 0},
                            listed=[{"statement_id": "st_old", "status": "unbalanced", "status_detail": "row 3"},
                                    {"statement_id": "st_ok", "status": "parsed", "status_detail": None}])
        out, summary = self.run_gate(cli)
        self.assertTrue(hermes_wakes(out))
        self.assertEqual(summary["problems"], [{"step": "outstanding", "statement_id": "st_old",
                                                "status": "unbalanced", "detail": "row 3"}])


if __name__ == "__main__":
    unittest.main()
