"""Postman cron gate: fetch new statement emails, wake the agent only on trouble.

Hermes runs this before the agent. Its stdout is put in the agent's prompt; a last line of
{"wakeAgent": false} skips the agent entirely (silent tick). Exit code is 0 whenever the gate
reached a decision, so Hermes only alerts when the gate itself is broken.

The mailbox is opened read-only by `hearthledger fetch`. Standard library only. Prints statement
ids, counts and problem descriptions — never addresses, subjects or message ids.
"""

import json
import os
import subprocess
import sys

TIMEOUT = 900


def _cli():
    if os.environ.get("HEARTHLEDGER_BIN"):
        return os.environ["HEARTHLEDGER_BIN"]
    home = os.environ.get("HERMES_REAL_HOME") or os.path.expanduser("~")
    return os.path.join(home, "code", "hearthledger", "bin", "hearthledger")


def _run(*args):
    """Run one CLI command. Returns (data, error): error is set unless the CLI exited 0 or 2 with a
    JSON object on stdout (the CLI contract), so a crash, a missing command or a kill always wakes."""
    env = {**os.environ, "HEARTHLEDGER_ACTOR": "bank-postman"}
    try:
        p = subprocess.run([_cli(), "--json", *args], capture_output=True, text=True, timeout=TIMEOUT, env=env)
    except (OSError, subprocess.TimeoutExpired) as e:
        return {}, f"{type(e).__name__}: could not run hearthledger {' '.join(args)}"
    try:
        data = json.loads(p.stdout) if p.stdout.strip() else None
    except json.JSONDecodeError:
        data = None
    if isinstance(data, dict) and "error" in data:
        return {}, str(data["error"])[:300]
    if p.returncode in (0, 2) and isinstance(data, dict):
        return data, None
    # stderr is not passed on: it may quote email content, and this output goes into the agent's prompt
    return {}, (f"hearthledger {' '.join(args)} exited {p.returncode} without a JSON result; "
                "run it by hand to see why")


def decide():
    summary = {"stage": "postman"}
    fetch, err = _run("fetch")
    if err:
        summary["problems"] = [{"step": "fetch", "error": err}]
        return summary, True
    summary["fetch"] = {"sources": fetch.get("sources", 0), "new": len(fetch.get("new_statements") or []),
                        "duplicates": fetch.get("duplicates", 0), "already_seen": fetch.get("already_seen", 0)}
    problems = [p for p in fetch.get("problems") or [] if isinstance(p, dict)]
    if problems:
        summary["problems"] = problems
    return summary, bool(problems)


def main():
    summary, wake = decide()
    print(json.dumps(summary, ensure_ascii=False))
    print(json.dumps({"wakeAgent": wake}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
