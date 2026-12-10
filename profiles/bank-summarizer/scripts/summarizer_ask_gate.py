"""Summarizer ask gate: compose each user's question batch and send it to WhatsApp as-is.

No model is involved: the ledger writes the message and `hermes send` delivers it, so the text is
exactly what the ledger produced. The agent is woken only when something fails. If a send fails the
batch is cancelled so its rows are asked again next time.

The target comes from HEARTHLEDGER_WHATSAPP_TO in the profile's .env (never in git), e.g.
whatsapp:<group id>@g.us. Unset means WhatsApp isn't set up yet: nothing is composed.
Standard library only. Prints batch ids and counts, never the message text.
"""

import json
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from summarizer_tag_gate import run  # noqa: E402

SEND_TIMEOUT = 120
_TARGET = re.compile(r"^whatsapp:[0-9A-Za-z._-]+@(g\.us|s\.whatsapp\.net|lid)$|^whatsapp:\+[0-9]{8,15}$")


def _hermes():
    return (os.environ.get("HERMES_BIN") or shutil.which("hermes")
            or os.path.join(os.environ.get("HERMES_REAL_HOME") or os.path.expanduser("~"), ".local", "bin", "hermes"))


def send(target, text):
    try:
        p = subprocess.run([_hermes(), "send", "--to", target, "--quiet", "--file", "-"], input=text,
                           capture_output=True, text=True, timeout=SEND_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"{type(e).__name__}: could not run hermes send"
    return None if p.returncode == 0 else f"hermes send exited {p.returncode}; check the WhatsApp connection"


def main():
    summary, problems, sent = {"stage": "summarizer-ask"}, [], []
    target = os.environ.get("HEARTHLEDGER_WHATSAPP_TO", "").strip()
    if not target:
        summary["whatsapp"] = "not configured"
    elif not _TARGET.match(target):
        problems.append({"step": "config", "error": "HEARTHLEDGER_WHATSAPP_TO is not a WhatsApp target "
                                                   "(whatsapp:<group id>@g.us)"})
    else:
        users, err = run("user", "list")
        if err:
            problems.append({"step": "user list", "error": err})
        for u in users.get("users") or []:
            batch, err = run("ask", "compose", "--user", u["user_id"])
            if err:
                problems.append({"step": "ask compose", "error": err})
                continue
            if not batch.get("batch_id"):
                continue
            err = send(target, batch["text"])
            if err:
                _, cancel_err = run("ask", "cancel", batch["batch_id"])
                problems.append({"step": "send", "batch_id": batch["batch_id"], "error": err,
                                 "cancelled": cancel_err is None})
            else:
                sent.append({"batch_id": batch["batch_id"], "items": len(batch.get("items") or [])})
        summary["sent"] = sent
    if problems:
        summary["problems"] = problems
    print(json.dumps(summary, ensure_ascii=False))
    print(json.dumps({"wakeAgent": bool(problems)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
