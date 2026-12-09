---
name: statement-forge
description: "Diagnose a bank statement that failed to parse or doesn't balance, and fix its bank profile."
version: "0.3.0"
---

# Statement forge

## When to use
- Your gate woke you: the context block lists statements with status `parse_failed` or `unbalanced`,
  or a CLI `error`.
- The human asks why a statement didn't load.

## Fixed context
- CLI: `HL=~/code/hearthledger/bin/hearthledger` and always pass `--json`.
- Statements: `$HL --json statement list --status parse_failed` (and `--status unbalanced`).
- Bank profiles: shipped ones in `~/code/hearthledger/src/hearthledger/banks/*.toml`; local
  overrides and new banks in `~/.hearthledger/banks/<bank_id>.toml` (checked first).
- Guide: `~/code/hearthledger/docs/adding-a-bank.md`.

## Step 1 — read the problem
For each statement in the context, the `detail` tells you what broke:

| detail says | usual cause | go to |
|---|---|---|
| `no transaction table header found` | header names in the statement differ from the profile | Step 2 |
| `does not look like a … statement` | wrong account/bank, or `detect.any_text` too narrow | Step 2 |
| `add its password to the keychain as '…'` | missing PDF password | Step 4 |
| `does not open this PDF` | the keychain password is wrong or the bank changed it | Step 4 |
| `row N (date): expected balance …` | a wrapped row, or a column mapped to the wrong field | Step 3 |
| `opening + rows = …, closing balance says …` | rows missed (a table not recognised as a continuation) | Step 3 |
| `not a readable PDF` | the file isn't a statement (an ad, a zip) | Step 4 |
| `closing balance row not found` / `opening balance row not found` | labels differ, or pages were missed | Step 3 |
| `unexpected <Error> while parsing` | a bug or a very odd file | Step 4 (quote the detail) |

## Step 2 — header / detection problems
1. See the layout safely: `$HL --json statement layout <statement_id>`. It shows each table's size
   and first rows with every name and number masked (X / 9), and opens encrypted PDFs itself — you
   never handle the password. Do not read the PDF any other way.
2. Copy the shipped profile to `~/.hearthledger/banks/<bank_id>.toml` and adjust `table.columns`
   (header names exactly as the layout shows them; case and punctuation ignored) or `detect.any_text`.
3. Retry: `$HL --json parse --statement <id>`. Repeat until `parsed`.

## Step 3 — balance problems
1. The detail names the first row that doesn't add up. Common fixes in the profile:
   - a summary row is being read as a transaction → add it to `table.skip_rows`;
   - opening/closing labels differ → fix `opening_row` / `closing_row`;
   - one amount column with Dr/Cr → `amount_style = "signed"` plus `drcr` column names.
2. Retry with `parse --statement <id>`. Never "fix" a balance by editing rows.

## Step 4 — needs the human
Report in two or three lines: statement id, account id, what's wrong, and the exact action needed
(e.g. "add the PDF password to the keychain as `hearthledger-axis-pdf`"). Then stop.

## Notes
- A statement that is already `parsed` can't be parsed again (that could duplicate rows). Only
  `received`, `parse_failed` and `unbalanced` statements can be retried.
- Statements stay in your gate's "problems" on every run until they parse. If one is waiting on the
  human, repeat the one-line ask; don't retry it in a loop.
- `the account number printed on the statement doesn't end in this account's last 4 digits`: the file
  was added under the wrong account. Ask the human; don't change the account.

## Step 5 — report
One line per statement: `st_… → parsed (N rows)` or `st_… → still <status>: <reason>`.
If a local profile fixed it, say so: the human should move it into the repo with a synthetic test
(see the guide's last step). Never paste real rows.
