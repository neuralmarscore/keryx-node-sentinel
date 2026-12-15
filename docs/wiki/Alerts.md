# Discord alerts

[← Wiki home](Home.md) · [🇩🇪 Deutsch](de/Alerts.md)

The Sentinel can send a message to a Discord (or Slack) channel when something goes wrong – even when no browser is open. The Sentinel itself must be running.

## Create a Discord webhook

1. In Discord, open your own server (or create one just for you).
2. Channel settings (gear icon) → **Integrations** → **Webhooks** → **New Webhook**.
3. Click **Copy Webhook URL**.

Treat this URL like a password: anyone who has it can post in that channel.

## Enter it in the Sentinel

Start menu → **🔔 Advanced: webhook alerts** → paste the URL → **Send test message**. You should see “test message – alerts are working.” in Discord.

## What you get a message for

| Problem | When |
|---|---|
| Miner not running | No miner process and the log has not changed for 5 minutes |
| Node not running | No wRPC answer, no node process, old log |
| GPU very hot | 85 °C or more. With several cards the message names the card |
| A card delivers no hashrate | With several cards, one card at 0 MH/s while the others run |
| Hashrate dropped | Last 10 minutes lower than the 24 hours before (threshold adjustable, needs 3 h of history) |
| Rig not answering / 0 MH/s | For rigs in the [farm](Farm.md) |

A problem must be seen twice in a row (about a minute) before it is reported, so short glitches do not spam you. While it lasts, the message repeats once an hour. When it is fixed you get a ✅ “problem resolved” message.

Messages use the language you picked in the start menu.
