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

## Layout (filled in phase by phase)

```text
profiles/<agent>/
  SOUL.md          persona and standing rules
  skills/          the agent's skills
  cron.yaml        schedule specs
scripts/           gate scripts installed into ~/.hermes/scripts/
install.sh         copies templates into ~/.hermes (dry run by default)
```

`install.sh` never touches a profile's `state.db`, `.env`, memories or sessions.

## Status

Phase 0: repo and leak guardrails. See the HearthLedger repo for the full phase plan.

## Data and secrets

See [SECURITY.md](SECURITY.md). After cloning:

```bash
git config core.hooksPath scripts/hooks
```

## License

[MIT](LICENSE)
