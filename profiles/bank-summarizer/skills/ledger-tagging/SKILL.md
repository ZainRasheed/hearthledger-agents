---
name: ledger-tagging
description: "Tag and summarise ledger rows the rules couldn't settle, in batches, with honest confidence."
version: "0.5.0"
---

# Ledger tagging

## When to use
Your tagging gate woke you: its output shows `tag.left` > 0 rows still untagged.

## Fixed context
- CLI: `HL=~/code/hearthledger/bin/hearthledger`, always with `--json`.
- Vocabulary (the only tags you may use):
  rent, groceries, dining, transport, fuel, salary, income, insurance, emi, utilities,
  subscriptions, medical, shopping, travel, investment, fees, cash, other.
  Transfer tags (`transfer:*`, `on-behalf`) are the linker's, never yours.
- Work files go in this profile's `workspace/` folder, never in a git repository.

## Loop (at most 4 batches per run)
1. `$HL --json pending --limit 25` gives rows with `tx_id`, `tx_date`, `amount` (negative =
   money out), `channel`, `narration_raw`, `counterparty` {name, kind} and `history` {tags, last_summary}.
2. For each row decide:
   - `tags`: usually one tag. Follow `history.tags` when it clearly points one way.
   - `summary`: ≤ 8 plain words ("Swiggy food order", "Monthly rent to landlord").
   - `confidence`: 0.9 when the merchant is obvious (a known brand, the history agrees); 0.7 for a
     reasonable reading; **below 0.6 when you are guessing** (a person's name with no history, a
     cryptic reference). Those rows will be asked on WhatsApp, which is the point.
   - `reason`: a few words on why ("food delivery brand", "same payee as rent before").
   - Person-to-person UPI with no history: tag `other`, confidence 0.3, summary "Payment to <first
     name>" or "From <first name>".
3. Write `{"items": [{"tx_id":…, "tags":[…], "summary":"…", "source":"model", "confidence":…,
   "reason":"…"}]}` to `workspace/batch.json` and run `$HL --json apply workspace/batch.json`.
   On an error, fix that item (it names the tx) and apply again; never drop rows silently.
4. Repeat until 4 batches are done or `pending` is empty.

## Unknown merchants
You may web-search the merchant **name only** (no amounts, dates, handles, account numbers). If it
is still unclear, use confidence below 0.6 and let the household answer.

## Report
One line: rows tagged, how many below 0.6 (they'll be asked), rows still pending.
