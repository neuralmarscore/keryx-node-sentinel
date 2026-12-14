# Keryx Node Sentinel

A local dashboard for Keryx miners (solo and pool): mining, node, wallet, AI tiers, price and history in one interface.
*Unofficial community tool, still in development – feedback welcome.*

<!-- Add your own screenshot as docs/screenshot.png (hide the wallet address!) and remove this comment markers:
![Keryx Node Sentinel](docs/screenshot.png)
-->

## Features

- **Mining & Rig:** hashrate, blocks, escrow, GPU temperature/VRAM/power, RAM, history (15 min to 24 h, stored in SQLite)
- **Multiple GPUs:** all NVIDIA cards are detected; the cards show the hottest GPU, average VRAM and total power, and a table lists each GPU. Alerts and power costs use all cards together
- **GPU support:** GPU stats (temperature, VRAM, power) currently require an NVIDIA GPU. Without one, those values show "n/a" and everything else (miner log, node, wallet, price, history) keeps working. AMD/Intel support can be added if there is demand
- **Solo and pool:** in pool mode shares, reject rate and an optional pool API
- **Node:** connection via JSON wRPC (port 24110), DAA score, balance; peers, blocks/s and orphans from the node log
- **Wallet:** balance straight from the node or an API, value in your chosen currency; measured balance change over 24 h / 7 d (real earnings, not only an estimate)
- **Alerts:** optional Discord/Slack webhook. Messages when the miner or node stops, the GPU exceeds 85 °C, or the hashrate drops (last 10 min vs. the 24 h before, threshold adjustable). Problems must persist ~1 min, repeat hourly, and a "resolved" message follows. Runs in a background thread, no browser needed (Streamlit must be running)
- **Efficiency & costs:** kH/s per watt, GPU power cost per day/month and net profit per day (set your electricity price in the sidebar)
- **Price & currency:** CoinPaprika (fallback: nonkyc); show balances and earnings in USD (default), EUR or GBP via the sidebar
- **AI & Inference:** the website's tier table, tier by VRAM, price calculator, and a live view of how many miners currently serve AI per tier (public read-only endpoint)
- **Ask Keryx AI (beta):** sending a Keryx AI request means signing a transaction with your wallet key. Sentinel never handles private keys, so this tab only explains the options and can talk to a plain HTTP gateway if you enter one. For real requests use the official [keryx-agent](https://github.com/Keryx-Labs/keryx-gateway), which keeps the key on your machine.
- **Update radar:** reports new GitHub releases for node, miner and Sentinel itself
- **Warnings:** miner or node not running, GPU too hot
- **Support export:** anonymized ZIP, created locally only

## Installation

Requires Python 3.10 or newer. Works on Windows and Linux (developed on Windows; GPU stats need an NVIDIA driver).

**Easiest:** double-click `start.bat` (Windows) or run `bash start.sh` (Linux/macOS). It creates a private Python environment, installs the packages and starts the dashboard.

Manual:

```
pip install -r requirements.txt
streamlit run app.py
```

The browser opens at http://localhost:8501. If `streamlit` is not found, use `python -m streamlit run app.py`.

Keep `app.py`, the `assets/` folder and `.streamlit/config.toml` together in the same folder.

## Setup

1. Open the sidebar (arrow at the top left) and enter your **wallet address** (`keryx:...`).
2. Enter your **miner version** (e.g. 0.18.4) so the update radar compares correctly.
3. If the logs are not found, set their paths via environment variables (see below).
4. The node must run with wRPC enabled (`ws://127.0.0.1:24110`) and, for the balance, with the UTXO index.

Your inputs are stored locally in `sentinel_state.json`, the history in `keryx_data.db`. Do not share either file.

## Environment variables (optional)

| Variable | Meaning |
|---|---|
| `KERYX_WALLET` | default wallet address |
| `KERYX_MINER_LOG` / `KERYX_NODE_LOG` | path to `keryx-miner.log` / `keryx.log` |
| `KERYX_NODE_WS` | wRPC address of the node (default `ws://127.0.0.1:24110`) |
| `KERYX_MINER_VERSION` / `KERYX_NODE_VERSION` | local versions for the update radar |
| `KERYX_MINER_REPO` / `KERYX_NODE_REPO` | GitHub repos for the update radar |
| `KERYX_POOL_API` | pool API URL, `{address}` is replaced |
| `KERYX_PAPRIKA_URL` / `KERYX_PRICE_URL` / `KERYX_FX_URL` | price and exchange-rate sources (`{code}` in the FX URL is the target currency) |
| `KERYX_PROVIDERS_URL` | AI providers endpoint (default `https://keryx-labs.com/api/v1/ai/providers`) |
| `KERYX_WEBHOOK` | Discord/Slack webhook URL for alerts (or enter it in the sidebar) |
| `KERYX_AI_URL` | URL of the AI gateway for the “Ask Keryx AI” tab |
| `KERYX_DB` | path of the history database |

Linux/macOS: `KERYX_NODE_LOG=/path/keryx.log streamlit run app.py`

Windows (PowerShell): `$env:KERYX_NODE_LOG="D:\path\keryx.log"; streamlit run app.py`

## Diagnostics

`wrpc_test.py` checks the connection to the node (enter your address at the top of the file).

## Notes

- Network hashrate and network share are estimates (formula unverified for Keryx).
- The per-request price draft comes from the Keryx Discord and is not an official tariff.
- Price data: Powered by [CoinPaprika](https://coinpaprika.com/coin/krx-keryx).
- The optional gateway field in the AI tab sends your question as a JSON POST (template editable in the sidebar) and reads `answer`/`text`/OpenAI-style `choices` plus `sources`/`citations`. The format is a guess until the official API exists. The bearer token is never saved to disk.
- Warnings and history only work while Streamlit is running.

## Releasing an update (maintainers)

The dashboard checks GitHub for newer releases of itself. To announce an update to everyone:

1. Raise `APP_VERSION` in `app.py` (e.g. `0.9.1`) and upload the changed files.
2. On GitHub create a **Release** with a higher tag (e.g. `v0.9.1`). Users then see an "UPDATE AVAILABLE" banner within about an hour.

Plain commits without a release do not trigger the banner.
