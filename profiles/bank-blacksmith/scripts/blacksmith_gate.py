"""Blacksmith cron gate: parse received statements, link transfers, wake the agent only on trouble.

Hermes runs this before the agent. Its stdout is put in the agent's prompt; a last line of
{"wakeAgent": false} skips the agent entirely (silent tick). Exit code is 0 whenever the gate
reached a decision, so Hermes only alerts when the gate itself is broken.

Standard library only. Prints ids, statuses, counts and the ledger's own status details, which
name row numbers and dates only — never narrations, names or amounts.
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
    """Run one CLI command. Returns (data, error): error is set unless the CLI exited 0 or 2 with a
    JSON object on stdout (the CLI contract), so a crash, a missing command or a kill always wakes."""
    env = {**os.environ, "HEARTHLEDGER_ACTOR": "bank-blacksmith"}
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
    last = (p.stderr.strip().splitlines() or [""])[-1][:300]
    return {}, last or f"hearthledger {' '.join(args)} exited {p.returncode} without a JSON result"


def decide():
    """Return (summary dict, wake bool)."""
    summary, problems, reported = {"stage": "blacksmith"}, [], set()

    parse, err = _run("parse")
    if err:
        problems.append({"step": "parse", "error": err})
    else:
        summary["parse"] = {k: parse.get(k, 0) for k in ("parsed", "failed", "inserted")}
        for r in parse.get("results", []):
            if isinstance(r, dict) and r.get("status") != "parsed":
                reported.add(r.get("statement_id"))
                problems.append({"step": "parse", "statement_id": r.get("statement_id"),
                                 "status": r.get("status"), "detail": r.get("detail")})

    link, err = _run("link")
    if err:
        problems.append({"step": "link", "error": err})
    else:
        # Proposed links are the Summarizer's job (it asks the users), not a Blacksmith problem.
        summary["link"] = {k: v for k, v in link.items() if isinstance(v, int)}

    # Statements that failed on an earlier run keep waking the agent until they're resolved, so a
    # failed or skipped agent run can't lose them.
    listed, err = _run("statement", "list")
    if err:
        problems.append({"step": "statement list", "error": err})
    else:
        for st in listed.get("statements", []):
            if isinstance(st, dict) and st.get("status") in ("parse_failed", "unbalanced") \
                    and st.get("statement_id") not in reported:
                problems.append({"step": "outstanding", "statement_id": st.get("statement_id"),
                                 "status": st.get("status"), "detail": st.get("status_detail")})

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
