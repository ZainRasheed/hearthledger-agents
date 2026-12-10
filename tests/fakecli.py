"""A fake `hearthledger` CLI and a gate runner for gate-script tests (synthetic outputs only)."""

import json
import os
import pathlib
import stat
import subprocess
import sys
import tempfile
import unittest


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
    GATE = None  # set by subclasses

    def fake_cli(self, responses):
        """responses: {command: (exit_code, json_or_None)}; command is the first CLI word, or the
        first two words ("ask compose") when that key exists."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        script = pathlib.Path(tmp.name) / "hearthledger"
        script.write_text(
            "#!" + sys.executable + "\n"
            "import json, os, sys\n"
            f"R = json.loads({json.dumps(json.dumps({k: list(v) for k, v in responses.items()}))})\n"
            "cmd = sys.argv[2]\n"
            "open(os.environ['GATE_LOG'], 'a').write(' '.join(sys.argv[2:]) + ' ' + "
            "os.environ.get('HEARTHLEDGER_ACTOR', '') + '\\n')\n"
            "code, out = R.get(' '.join(sys.argv[2:4])) or R[cmd]\n"
            "if out is not None: print(json.dumps(out))\n"
            "if code not in (0, 2): print('boom: database is locked', file=sys.stderr)\n"
            "sys.exit(code)\n")
        script.chmod(script.stat().st_mode | stat.S_IEXEC)
        self.log = pathlib.Path(tmp.name) / "log"
        return str(script)

    def fake_hermes(self, code=0):
        """A fake `hermes` whose `send` records its arguments and stdin."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        script = pathlib.Path(tmp.name) / "hermes"
        self.sent = pathlib.Path(tmp.name) / "sent"
        script.write_text(
            "#!" + sys.executable + "\n"
            "import json, sys\n"
            f"open({str(self.sent)!r}, 'a').write(json.dumps({{'argv': sys.argv[1:], 'stdin': sys.stdin.read()}}) + '\\n')\n"
            f"sys.exit({code})\n")
        script.chmod(script.stat().st_mode | stat.S_IEXEC)
        return str(script)

    def sends(self):
        return [json.loads(l) for l in self.sent.read_text().splitlines()] if self.sent.exists() else []

    def run_gate(self, cli, env_extra=None):
        if not hasattr(self, "log"):
            self.log = pathlib.Path(tempfile.mkdtemp()) / "log"
        # Never let a gate reach the real `hermes` (it could send a message): a dead path unless a
        # test supplies a fake.
        env = {**os.environ, "HEARTHLEDGER_BIN": cli, "GATE_LOG": str(self.log),
               "HERMES_BIN": "/nonexistent/hermes", **(env_extra or {})}
        env = {k: v for k, v in env.items() if v is not None}
        p = subprocess.run([sys.executable, str(self.GATE)], capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(p.returncode, 0, p.stderr)
        return p.stdout, json.loads(p.stdout.splitlines()[0])
