---
name: period-report
description: "Write the month's household spending summary from the ledger's numbers."
version: "0.5.0"
---

# Period report

## When to use
The monthly job (1st of the month) or someone asks "how did we do last month?".

## Steps
1. Month: the previous calendar month as `YYYY-MM` unless asked otherwise.
2. For each user in `$HL --json user list`: `$HL --json report --month YYYY-MM --user <user_id>`.
   Amounts are in paise (divide by 100) and are positive spend.
3. Write ≤ 8 short lines per person:
   - total spend and income;
   - top 3 tags, each with the change vs the previous month when it moved by more than 20%;
   - the biggest single spend (counterparty and amount);
   - open work: rows `new` (not yet tagged) and `asked` (waiting on answers).
4. Say plainly when numbers are incomplete (many `new` or `untagged` rows).

Use ₹ with Indian grouping (₹1,23,456). No account numbers, no raw narrations.
