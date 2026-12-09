"""Blacksmith cron gate: parse received statements, link transfers, wake the agent only on trouble.

Hermes runs this before the agent. Its stdout is put in the agent's prompt; a last line of
{"wakeAgent": false} skips the agent entirely (silent tick). Exit code is 0 whenever the gate
reached a decision, so Hermes only alerts when the gate itself is broken.

Standard library only. Prints ids, statuses and counts — never narrations, names or amounts.
"""

import json
import os
import subprocess
import sys

TIMEOUT = 600


def _cli():
    if os.environ.get("HEARTHLEDGER_BIN"):
        return os.environ["HEARTHLEDGER_BIN"]
    home = os.environ.get("HERMES_REAL_HOME") or os.path.expanduser("~")
    return os.path.join(home, "code", "hearthledger", "bin", "hearthledger")


def _run(*args):
    env = {**os.environ, "HEARTHLEDGER_ACTOR": "bank-blacksmith"}
    try:
        p = subprocess.run([_cli(), "--json", *args], capture_output=True, text=True, timeout=TIMEOUT, env=env)
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, {"error": f"{type(e).__name__}: could not run hearthledger {' '.join(args)}"}
    try:
        data = json.loads(p.stdout) if p.stdout.strip() else {}
    except json.JSONDecodeError:
        data = {"error": "hearthledger printed non-JSON output"}
    if p.returncode == 1 and "error" not in data:
        data["error"] = (p.stderr.strip().splitlines() or ["unknown error"])[-1][:300]
    return p.returncode, data


def decide():
    """Return (summary dict, wake bool)."""
    summary, problems = {"stage": "blacksmith"}, []

    code, parse = _run("parse")
    if code == 1:
        problems.append({"step": "parse", "error": parse.get("error")})
    else:
        summary["parse"] = {k: parse.get(k, 0) for k in ("parsed", "failed", "inserted")}
        for r in parse.get("results", []):
            if r.get("status") != "parsed":
                problems.append({"step": "parse", "statement_id": r.get("statement_id"),
                                 "status": r.get("status"), "detail": r.get("detail")})

    code, link = _run("link")
    if code == 1:
        problems.append({"step": "link", "error": link.get("error")})
    else:
        # Proposed links are the Summarizer's job (it asks the users), not a Blacksmith problem.
        summary["link"] = {k: v for k, v in link.items() if isinstance(v, int)}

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
