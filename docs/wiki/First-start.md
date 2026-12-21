# First start

[← Wiki home](Home.md) · [🇩🇪 Deutsch](de/First-start.md)

On the very first start you see a short privacy note. Click **Got it**.

## The settings

All settings live in the **SETTINGS & INFO** tab, the last one in the taskbar. The round logo at the bottom left opens a small menu with the language, the animation switch and a shortcut to the settings. Everything you enter is saved automatically.

## 1. Language

In the menu at the bottom left, or in the settings under **General**: **English, Deutsch, Русский, 中文**. The first start follows your system language. All texts, alerts and the diagnosis switch over; technical words like hashrate, node and wallet stay as they are.

## 2. Wallet address

Enter your address starting with `keryx:`. Pool miners can paste their pool login (`keryx:ADDRESS.rig01`) – the worker name is ignored.

The balance comes from the keryx-labs.com API or, if you switch that off, from your own node.

## 3. Mining mode

- **Solo:** you mine against your own node; blocks and escrow come from the miner log.
- **Pool:** for example Suprnova. Enter the pool fee (Suprnova: 1 %) and optionally a pool API URL for pending and paid amounts.

## 4. Miner build and version

Pick **Suprnova fork (keryx-miner-supr)** or **Official (keryx-miner)** and enter its version (for example 0.18.4 for the fork, 0.6.3 for the official miner). This is used for the update check and the diagnosis. With the miner API on, the real version is read automatically.

## 5. Miner API (recommended)

Start your miner with `--api-bind 127.0.0.1:4067`. The Sentinel then reads the live hashrate **per GPU** and the miner version. Without it, everything comes from the miner log as before.

## 6. Optional extras

| Setting | What it does | Page |
|---|---|---|
| Currency, electricity price | Shows values in USD, EUR or GBP; power cost and net profit per day | – |
| Farm | Watch your other rigs | [Farm](Farm.md) |
| Alerts | Push to your phone (ntfy), e-mail or Discord/Slack on problems | [Alerts](Alerts.md) |
| Farm control (FARM tab) | Steer Keryx Mining OS rigs (miner, reboot, overclock, watchdog) | [Farm](Farm.md) |
| Diagnosis AI | Let a local AI explain problems | [Diagnosis AI](Diagnosis-AI.md) |
| Privacy | Switch off each online lookup | [PRIVACY.md](../../PRIVACY.md) |
| Open on your phone | Address and QR code for your home network | – |

Next: [The tabs](Tabs.md)
