# HearthLedger Agents

The agent pipeline for [HearthLedger](https://github.com/ZainRasheed/hearthledger): five Hermes Agent profiles that collect bank
statements, build the ledger, and keep it tidy. This repo holds their **definitions only**: persona,
skills, schedules and gate scripts. It never holds their live state, memories or credentials.

## The pipeline

| Order | Agent | Job | Runs as |
|---|---|---|---|
| 1 | Onboarder | Sets up users, accounts and groups; requests statements | Conversation |
| 2 | Postman | Sets up email access; downloads statements | Script first, wakes the model on failure |
| 3 | Blacksmith | Parses statements, dedupes, links transfers | Script first, wakes the model on failure |
| 4 | Summarizer | Tags and summarises; asks users on WhatsApp | Model, in small batches |
| 5 | Steward | Orchestrates, monitors and rates every run | Schedule + kanban |

Agents hand work to each other as linked cards on the Hermes kanban, one at a time, so they share a
single local model without fighting over it.

## Layout

Each agent is a [Hermes profile distribution](https://hermes-agent.nousresearch.com/docs/user-guide/profile-distributions):

```text
profiles/<agent>/
  distribution.yaml   manifest; distribution_owned lists exactly what gets installed
  SOUL.md             persona and standing rules
  config.yaml         model settings (local LM Studio); kept if you edit it
  skills/<skill>/     the agent's skills
  scripts/            cron gate scripts (stdlib Python)
  cron/jobs.json      schedules; installed PAUSED
tests/                gate scripts against a fake ledger CLI; distribution consistency
install.sh            dry run by default; --apply runs `hermes profile install`
```

Hermes never copies or replaces a profile's `.env`, memories, sessions, `state.db` or logs.

## Install

```bash
./install.sh            # dry run
./install.sh --apply    # install or update every profile
hermes -p bank-blacksmith cron list
hermes -p bank-blacksmith cron resume blacksmith-forge   # when you're ready
```

The agents expect the ledger checkout at `~/code/hearthledger` (its `bin/hearthledger`).

## Status

| Phase | Agent | State |
|---|---|---|
| 3 | Blacksmith (`bank-blacksmith`) | gate + statement-forge skill |
| 4 | Postman (`bank-postman`) | read-only fetch gate + mailbox-setup skill |
| 5 | Summarizer (`bank-summarizer`) | tag gate, WhatsApp ask gate, tagging / answers / monthly-report skills ([WhatsApp setup](docs/whatsapp-setup.md)) |
| 6 | Onboarder (`bank-account-clerk`) | profile exists, adopted in its phase |
| 7 | Steward (`bank-steward-orchestrator`) | profile exists, adopted in its phase |

## Data and secrets

See [SECURITY.md](SECURITY.md). After cloning:

```bash
git config core.hooksPath scripts/hooks
```

## License

[MIT](LICENSE)
