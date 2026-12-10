# WhatsApp for the Summarizer

The Summarizer sends each person's questions to the household's WhatsApp group and reads replies
there. **You** do every step below. Agents never pair numbers, see QR codes or edit `.env` files.

## Why a separate number
Hermes connects through WhatsApp's linked-devices protocol, which is not an official API. Hermes's
docs recommend a **dedicated number** for bots: your own account isn't put at risk, and the bot only
ever talks in the household group. Any spare SIM, prepaid number or eSIM works.

## Steps
1. **Pair the bot number to this profile.** On this Mac:
   ```bash
   hermes -p bank-summarizer whatsapp
   ```
   Choose **bot** mode. On the phone with the bot number, go to WhatsApp → Settings → Linked devices
   → Link a device, then scan the QR code. The session is saved in
   `~/.hermes/profiles/bank-summarizer/platforms/whatsapp/`. Never copy it anywhere or commit it.
2. **Make a group** with the household members and the bot number, e.g. "HearthLedger".
3. **Find the group's id.** Send one message in the group. Then run
   `hermes -p bank-summarizer send --list whatsapp`. The id ends in `@g.us`. If it isn't listed, set
   `WHATSAPP_DEBUG=true` in the profile's `.env`, restart the gateway, send a message, and look for
   `@g.us` in the bridge log. Remove the debug setting afterwards.
4. **Allow only that group and its people.** In `~/.hermes/profiles/bank-summarizer/.env` (mode 600,
   never in git):
   ```bash
   WHATSAPP_MODE=bot
   WHATSAPP_GROUP_ALLOWED_USERS=<group id>@g.us
   WHATSAPP_ALLOWED_USERS=<each member's number with country code, no +, comma-separated>
   HEARTHLEDGER_WHATSAPP_TO=whatsapp:<group id>@g.us
   ```
   The profile's `config.yaml` already sets the group policy to `allowlist`, ignores strangers'
   messages, hides tool chatter, and keeps one conversation per group.
5. **Let the host gateway serve this profile.** Run `hermes gateway restart`, then
   `hermes gateway status --profile bank-summarizer`. Its WhatsApp adapter should show as connected.
6. **Test once.** Run `hermes -p bank-summarizer cron run hlsumask0001`. If anything is waiting to
   be asked, a numbered message arrives in the group. Reply e.g. `1 dining`, and the bot confirms.

## What goes to WhatsApp
- Only the rows being asked about: date, amount, counterparty name, and the account as
  `label ••last4`.
- The monthly summary, if you later switch that job's delivery to the group.
- Never full account numbers, statements or raw bank narrations.

## Turning it off
Clear `HEARTHLEDGER_WHATSAPP_TO`, and the ask job stops composing questions. Unlink the device from
the bot phone to cut the connection completely.
