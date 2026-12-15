# The tabs

[← Wiki home](Home.md) · [🇩🇪 Deutsch](de/Tabs.md)

The tabs sit in the taskbar at the bottom. On small windows only the icon of the inactive tabs is shown. The tray at the bottom right shows whether the node or live stream is connected (green = system active, orange = limited) and the time.

## MINING & RIG

Your rig at a glance.

- **Network & wallet:** wallet balance, escrow (rewards not yet released – the 20 % service bond is locked about 22 hours, so rewards arrive late), DAA score, network difficulty.
- **Live network:** blocks per minute of the whole network.
- **Hardware & mining:** hottest GPU temperature, average VRAM, total power, system RAM, and efficiency (kH/s per watt). With an electricity price: power cost and net profit per day.
- **Miner statistics:** hashrate, blocks (solo) or shares and reject rate (pool), AI requests.
- **Charts:** temperature/VRAM/RAM, hashrate and power over the chosen history range.
- **Earnings estimate:** KRX and money per block and per day.

## GPUS

One row per graphics card: status (🟢 OK, 🟠 warm, 🔴 very hot or no hashrate), hashrate, temperature, fan, power, kH/s per watt, VRAM and load. Below: temperature and hashrate per card over time (one point every 30 s).

- Hashrate per card needs the **miner API**.
- Temperature, fan, power and VRAM need an **NVIDIA** card or an **AMD** card **under Linux**. AMD under Windows shows the hashrate only.

## FARM

All your rigs in one table: online status, hashrate, GPUs, accepted and rejected shares, miner version, last answer. Plus rigs online, farm hashrate, a farm estimate per day and the farm hashrate history. How to set it up: [Farm](Farm.md).

## AI & INFERENCE

- Your **tier** (by VRAM), the model and the tier reward.
- **AI requests (recorded):** how many inference requests your miner completed in the last hour, 24 hours and 7 days, and requests per hour as a chart. Only the time is stored, never the content.
- **Good to know:** proof-of-model, reward split, probation for new addresses, strikes.
- **AI providers online:** how many miners currently serve each tier.
- **Price draft and cost calculator** (draft from the Keryx Discord, not an official tariff).

## ASK KERYX AI

A real Keryx AI request means signing a transaction with your wallet key. The Sentinel never handles private keys, so this tab explains the options and can talk to a gateway you run yourself (for example a local keryx-gateway). For real requests use the official [keryx-agent](https://github.com/Keryx-Labs/keryx-gateway).

## SETTINGS & INFO

- **Diagnosis:** a rule-based check that always runs (miner/node down, heat, hashrate drop, few peers, orphans, reject rate, old miner version, trends …). Optionally ask the [Diagnosis AI](Diagnosis-AI.md) a question.
- **Forecast & milestone**, **network details**, **wallet history** (real, measured balance change), **trends & projection**, **node** details from the node log.
- **Data sources:** where each value comes from and whether it works.
- **Help & support:** the **🐞 Report a problem on GitHub** button.
