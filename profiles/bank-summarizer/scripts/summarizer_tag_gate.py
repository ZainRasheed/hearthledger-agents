"""Summarizer tagging gate: tag what rules and history settle, wake the model only for the rest.

Hermes runs this before the agent; a last stdout line of {"wakeAgent": false} skips the agent.
Standard library only. Prints counts only; CLI stderr is never passed on (it could quote bank data).
"""

import json
import os
import subprocess
import sys

TIMEOUT = 600
ACTOR = "bank-summarizer"


def _cli():
    if os.environ.get("HEARTHLEDGER_BIN"):
        return os.environ["HEARTHLEDGER_BIN"]
    home = os.environ.get("HERMES_REAL_HOME") or os.path.expanduser("~")
    return os.path.join(home, "code", "hearthledger", "bin", "hearthledger")


def run(*args, ok=(0, 2)):
    """(data, error). error is set unless the CLI exited with a code in `ok` and a JSON object."""
    env = {**os.environ, "HEARTHLEDGER_ACTOR": ACTOR}
    try:
        p = subprocess.run([_cli(), "--json", *args], capture_output=True, text=True, timeout=TIMEOUT, env=env)
    except (OSError, subprocess.TimeoutExpired) as e:
        return {}, f"{type(e).__name__}: could not run hearthledger {' '.join(args[:2])}"
    try:
        data = json.loads(p.stdout) if p.stdout.strip() else None
    except json.JSONDecodeError:
        data = None
    if isinstance(data, dict) and "error" in data:
        return {}, str(data["error"])[:300]
    if p.returncode in ok and isinstance(data, dict):
        return data, None
    return {}, (f"hearthledger {' '.join(args[:2])} exited {p.returncode} without a JSON result; "
                "run it by hand to see why")


def main():
    summary = {"stage": "summarizer-tag"}
    data, err = run("tag", "auto")
    if err:
        summary["problems"] = [{"step": "tag auto", "error": err}]
        wake = True
    else:
        summary["tag"] = {k: data.get(k, 0) for k in ("rule", "history", "left")}
        wake = summary["tag"]["left"] > 0
    print(json.dumps(summary, ensure_ascii=False))
    print(json.dumps({"wakeAgent": wake}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
