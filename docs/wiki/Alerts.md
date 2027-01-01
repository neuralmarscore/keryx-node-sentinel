# Alerts: phone, e-mail, Discord

[← Wiki home](Home.md) · [🇩🇪 Deutsch](de/Alerts.md)

The Sentinel can tell you when something goes wrong – even when no browser is open. The Sentinel itself must be running. Use one way or several: **SETTINGS & INFO** → **Alerts: phone, e-mail, Discord** → **Send test message**.

## Push to your phone (ntfy)

[ntfy](https://ntfy.sh) is a free, open-source push service with an app for Android (Google Play, F-Droid) and iPhone.

1. Tick **Send push messages**. The Sentinel makes a long random topic, e.g. `keryx-1HXiiYtxxAbIVOlQmdo6Dsz1`.
2. Android: scan the QR code shown below the topic with the phone's camera – the ntfy app opens and subscribes. Or in the app tap **+**, enter the topic, **Subscribe**.
3. Press **Send test message**.

The topic works like a password: anyone who knows it can read your alerts. **New topic** makes a fresh one. You can also run your own ntfy server and enter its address (plus an access token if it is protected).

## E-mail

Tick **Send e-mails** and enter your mail provider's SMTP server, port, login, password and the address to send to. Gmail: `smtp.gmail.com`, port `587`, and an [app password](https://myaccount.google.com/apppasswords) instead of your normal password. Port 465 uses TLS from the start, every other port STARTTLS; the password is never sent unencrypted. It is stored only on this PC in `notify_secrets.json`.

## Discord / Slack webhook

1. In Discord, open your own server (or create one just for you).
2. Channel settings (gear icon) → **Integrations** → **Webhooks** → **New Webhook**.
3. Click **Copy Webhook URL** and paste it into **Webhook URL**.

Treat this URL like a password: anyone who has it can post in that channel.

## What you get a message for

| Problem | When |
|---|---|
| Miner not running | No miner process and the log has not changed for 5 minutes |
| Node not running | No wRPC answer, no node process, old log |
| GPU very hot | 85 °C or more. With several cards the message names the card |
| A card delivers no hashrate | With several cards, one card at 0 MH/s while the others run |
| Hashrate dropped | Last 10 minutes lower than the 24 hours before (threshold adjustable, needs 3 h of history) |
| News about your tier | Your tier holds clearly more blocks over 24 hours than on average over 7 days, or the tier reserve no longer pays your bonus in full (only tiers above 100 %), and when it does again. Told once, not every hour; can be switched off |
| Rig not answering / 0 MH/s | For rigs in the [farm](Farm.md) |
| Watchdog step | A [Mining OS rig](Farm.md#5-farm-control-keryx-mining-os-rigs) restarted its hanging miner, gave up after 3 restarts in an hour, or rebooted because the driver lost a GPU (sent once per step) |

A problem must be seen twice in a row (about a minute) before it is reported, so short glitches do not spam you. While it lasts, the message repeats once an hour. When it is fixed you get a ✅ “problem resolved” message.

Messages use the language you picked in the dashboard.
