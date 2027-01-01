# The tabs

[← Wiki home](Home.md) · [🇩🇪 Deutsch](de/Tabs.md)

The tabs sit in the taskbar at the bottom. On small screens the tabs show their icons only. The tray at the bottom right shows the state (green = mining and all cards OK, orange = limited, red = no connection to the Sentinel) and the time. All live values update every second.

## MINING & RIG

Your rig at a glance.

- **Network & wallet:** wallet balance, escrow (rewards not yet released – the 20 % service bond is locked about 22 hours, so rewards arrive late), DAA score, network difficulty.
- **Live network:** blocks per minute of the whole network.
- **Hardware & mining:** hottest GPU temperature, average VRAM, total power, system RAM, and efficiency (kH/s per watt). With an electricity price: power cost and net profit per day.
- **Miner statistics:** hashrate, blocks (solo) or shares and reject rate (pool), AI requests.
- **Charts:** temperature/VRAM/RAM, hashrate and power over the chosen history range.
- **Earnings estimate:** KRX and money per block and per day.
- **Miner holder reward:** your bracket (5–100 %), holding ratio (balance ÷ daily production, 240× = full reward since First Contact, 120× before), KRX missing for the next bracket, the last 24 h split into wallet, escrow, burned, tier reserve and inference, and the bracket ladder. Live from keryx-labs.com; in pool mode for the pool's mining address if you enter it in the settings.

## EARNINGS & POOLS

- **Earnings calculator:** what you can expect per day, week and month, in KRX and your currency. It counts your AI tier reward, the holder reward bracket, the 20 % service bond that comes back after about 22 h, the pool fee and AI inference rewards. Your live values are filled in; change any of them to see "what if" ("Fill in my live values again" brings them back).
- **Why you earn more or less than the day before:** compares your expected earnings of the last 24 hours with the 24 hours before and splits the difference into its reasons: network hashrate, KRX price, your own hashrate, holder reward, tier reward, block subsidy and pool fee. Fixed arithmetic, no AI; luck with blocks is not in it. The Sentinel records the values itself every 10 minutes while it runs, so the first comparison needs at least 3 hours from each of two days.
- **What would bring you more:** holding more KRX, another tier that fits your card, or 10 % less power, each with the gain per day, what it needs and the risk. Nobody knows your hashrate with another model or less power in advance, so the Sentinel shows how much hashrate you may lose before it stops paying off.
- **What you get per block:** one block step by step: the whole subsidy, what arrives in your wallet right away (the amount the block explorer shows), the service bond, the pool fee and the total. Before the upgrade also with the First Contact values.
- **Where the KRX go:** the whole subsidy of your blocks split into what you keep, the bond, what goes to the tier reserve, what is burned, research & development and the pool fee.
- **After First Contact** (only shown before the upgrade): your tier, tier reward and holder bracket now and from the upgrade on, with the same hashrate and the same KRX.
- **How full each tier is and what it pays you:** the share of all blocks that T0 to T8 found in the last hour, 24 hours or 7 days (public data from keryx-labs.com), and what each tier would pay with the same hashrate. A note appears when a tier holds clearly more blocks over 24 hours than on average over 7 days. Tiers your card is too small for are dimmed. Below the table you see the tier reserve, which pays the bonus of the tiers above 100 %: how many KRX are in it and whether it pays the full bonus. If it runs short, the table counts with the smaller bonus. The curves show how the share of a tier and the reserve change over 24 hours, 7 or 30 days. The Sentinel records them itself every 10 minutes while it runs, so they start empty.
- **Expected vs. received:** what the dashboard expected over the last days next to what really came into your wallet, and the luck in % (100 % = as expected).
- **KRX pools:** the known pools with fee, holder bracket, payout, minimum payout and expected KRX per day. Enter a pool's mining address to see its live holder bracket. "Test pools" measures the ping from your PC. Pick a pool and press "Use this pool", then create the miner start file again.

## GPUS

One row per graphics card: status (🟢 OK, 🟠 warm, 🔴 very hot or no hashrate), hashrate, temperature, fan, power, kH/s per watt, VRAM and load. Below: temperature and hashrate per card over time (one point every 30 s).

- Hashrate per card needs the **miner API**.
- Temperature, fan, power and VRAM need an **NVIDIA** card or an **AMD** card **under Linux**. AMD under Windows shows the hashrate only.

## FARM

All your rigs in one table: online status, hashrate, GPUs, accepted and rejected shares, miner version, last answer. Plus rigs online, farm hashrate, a farm estimate per day and the farm hashrate history. How to set it up: [Farm](Farm.md).

## AI & INFERENCE

- Your **tier** (by VRAM), the model and the tier reward.
- **AI requests (recorded):** how many inference requests your miner completed in the last hour, 24 hours and 7 days, and requests per hour as a chart. Only the time is stored, never the content.
- **Every AI request, timed:** each request your miner answers is followed through the miner log, to about a second: waiting (seen → GPU start), on the GPU (the model writes the answer), to the network (answer accepted), and in total. Cards show the average with median, fastest and slowest; plus answered vs. started, how long mining paused for AI in 24 h, KRX earned per request (inference rewards ÷ answered requests) and audit challenges answered. A chart and a table list the last requests. Pool mode is timed too (the pool sends the request id). Only times, the short request id and max_tokens are stored.
- **Inference service:** answered and paid requests, standing, misses in a row, strikes and pending burns (live from keryx-labs.com).
- **Good to know:** proof-of-model, reward split, probation for new addresses, strikes.
- **AI providers online:** how many miners currently serve each tier.
- **Prices and cost calculator:** USD prices per request from keryx-node v1.7.0 (before First Contact: a draft from the Keryx Discord). Answer tokens cost 6 times as much as prompt tokens.

## GATEWAY

Everything about your local [keryx-gateway](https://github.com/Keryx-Labs/keryx-gateway):

- **Status:** online or not, response time of the health check, whether the API key is accepted, number of models and the cheapest price.
- **Models and prices:** live from your gateway (`/v1/models`): every tier with its model, price per request in KRX and your currency, and how many miners serve it. Your own tier is highlighted.
- **Your requests through the gateway:** requests and KRX spent today (UTC, like the gateway's daily limit), the share of your daily limit as a bar (enter the limit in the same tab), answer times and the last 10 requests.
- **Setup** in five steps.

The Sentinel only reads `/healthz` and `/v1/models`, which cost nothing. Paid requests are only sent from ASK KERYX AI.

## ASK KERYX AI

Ask the Keryx AI directly from the Sentinel. Every answer is a paid request on the Keryx network, signed with a wallet key. The Sentinel never handles keys, so it talks to the official [keryx-gateway](https://github.com/Keryx-Labs/keryx-gateway), which keeps its own wallet on your PC:

1. Download keryx-gateway from its [releases](https://github.com/Keryx-Labs/keryx-gateway/releases).
2. Create its wallet with `keryx-agent init`, send some KRX to the address it prints, choose an API key (`KERYX_GATEWAY_API_KEY`) and start `keryx-gateway`.
3. In the **GATEWAY** tab enter the URL `http://127.0.0.1:8788` and your API key. The request format (**OpenAI-compatible**) and model (**auto**) are already right; they are in SETTINGS & INFO → **AI requests & diagnosis**.

Pick a tier with a chat model (T2 and T4–T8 since First Contact, T2–T7 before) and ask. Under each answer you see the real cost in KRX, the request transaction and the block. Sources from the gateway's web search are listed too. Asking the same question again within 10 minutes returns the saved answer instead of paying twice. Spending limits are set in the gateway (`KERYX_GATEWAY_MAX_COST_SOMPI`, `KERYX_GATEWAY_DAILY_LIMIT_SOMPI`).

## SETTINGS & INFO

- **Settings:** wallet, miner and node, start file for the miner, farm, alerts, AI, privacy and the address for your phone. Every change is saved at once.
- **Diagnosis:** a rule-based check that always runs (miner/node down, heat, hashrate drop, few peers, orphans, reject rate, old miner version, trends …). Optionally ask the [Diagnosis AI](Diagnosis-AI.md) a question.
- **Forecast & milestone**, **network details**, **wallet history** (real, measured balance change), **trends & projection**, **node** details from the node log.
- **Data sources:** where each value comes from and whether it works.
- **Help & support:** the **🐞 Report a problem on GitHub** button.
