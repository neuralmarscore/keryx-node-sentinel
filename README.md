<div align="center">

<img src="sentinel/web/static/favicon.svg" alt="" width="96">

# Keryx Node Sentinel

**The local dashboard for Keryx miners, solo and pool.**<br>
Graphics cards, node, wallet, AI and earnings in one place, live every second.

**[⬇ Download](https://github.com/neuralmarscore/keryx-node-sentinel/releases/latest)** · **[Installation](#installation)** · **[User guide](docs/wiki/Home.md)** · **[Anleitung (Deutsch)](docs/wiki/de/Home.md)** · **[Earnings calculator](https://neuralmarscore.github.io/keryx-node-sentinel/calculator/)**

<a href="docs/screenshot.png"><img src="docs/screenshot.png" alt="The dashboard: six graphics cards in 3D, hashrate, temperature, power and earnings" width="100%"></a>

<table>
<tr>
<td width="50%" align="center"><a href="docs/images/earnings.jpg"><img src="docs/images/earnings.jpg" alt="Earnings calculator with tier reward, holder bracket and pool fee" width="100%"></a><br><b>Earnings &amp; pools</b></td>
<td width="50%" align="center"><a href="docs/images/gpus.jpg"><img src="docs/images/gpus.jpg" alt="One card per graphics card with temperature, fan, VRAM and load" width="100%"></a><br><b>GPUs</b></td>
</tr>
<tr>
<td width="50%" align="center"><a href="docs/images/farm.jpg"><img src="docs/images/farm.jpg" alt="All rigs in one table with farm control" width="100%"></a><br><b>Farm</b></td>
<td width="50%" align="center"><a href="docs/images/ai.jpg"><img src="docs/images/ai.jpg" alt="AI requests per hour and answer times" width="100%"></a><br><b>AI &amp; inference</b></td>
</tr>
<tr>
<td width="50%" align="center"><a href="docs/images/settings.jpg"><img src="docs/images/settings.jpg" alt="Settings in nine sections" width="100%"></a><br><b>Settings &amp; info</b></td>
<td width="50%" align="center"><a href="docs/node-os.gif"><img src="docs/node-os.gif" alt="Start-up screen, lock screen, sign-in and dashboard" width="100%"></a><br><b>Start-up</b></td>
</tr>
</table>

<sub>Click a picture to enlarge it. All pictures show example data.</sub>

</div>

*Unofficial community tool for Windows and Linux, free and open source (GPL-3.0), still in development. Feedback is welcome.*

## Why this tool

Most mining dashboards show hashrate and temperature. The Keryx Node Sentinel is built around how Keryx works:

- **Made for Keryx:** your own node, the wallet balance over time, the AI tiers, and how many miners currently serve AI per tier.
- **Understands problems, not just numbers:** a rule-based diagnosis (and, if you want, a local AI that explains it in plain words) points at likely causes like heat, few peers or a sinking hashrate.
- **Private by design:** it only reads your own logs and public data, never touches private keys, keeps no wallet address in its history (only a hash), and its support export strips addresses, IPs and user names.
- **Runs on your machine:** one install script, no account, no cloud. The AI part is optional and can run fully local.

## Download (no Python needed)

Each release on the [Releases page](../../releases) comes with ready-made programs built automatically by GitHub: `KeryxNodeSentinel-windows.zip` and `KeryxNodeSentinel-linux.zip`. Unpack the ZIP anywhere, start `KeryxNodeSentinel` (`KeryxNodeSentinel.exe` on Windows) and the dashboard opens in its own window. Your settings and history are stored next to the program, so keep that folder.

- **Only download it here.** Nobody else publishes official versions. How to check a download: [Is my Sentinel genuine?](docs/wiki/Genuine.md)
- Windows may show a SmartScreen or antivirus warning, because the program is not code-signed. Choose "More info" -> "Run anyway" if you trust it, or use the Python version below, which you can read in full.
- The first start can take a few seconds while the program unpacks.
- To remove it, delete the folder: [Uninstalling](docs/wiki/Installation.md#uninstalling).

### Code signing policy

The Windows program is not signed yet. The project wants to use the SignPath Foundation for this. Once it is accepted: free code signing provided by [SignPath.io](https://about.signpath.io), certificate by [SignPath Foundation](https://signpath.org). Team roles, what gets signed and privacy: [code signing policy](CODE_SIGNING_POLICY.md), [privacy policy](PRIVACY.md).

## Features

Click a topic to open it. Every tab is explained in the [user guide](docs/wiki/Tabs.md).

<details>
<summary><b>Mining, GPUs and node</b></summary>

- **Live, every second:** the values come over one open connection and count up smoothly, without the page reloading. Your cards stand in a 3D rack: the fans turn and the colour shows the temperature; drag to look around
- **Mining & Rig:** hashrate, blocks, escrow, GPU temperature/VRAM/power, RAM, history (15 min to 24 h, stored in SQLite)
- **GPUs tab:** one row per card with status, hashrate, temperature, fan, power, kH/s per watt, VRAM and load, plus temperature and hashrate charts per card. Works for 1 to many cards; the cards on the first tab show the hottest GPU, average VRAM and total power
- **GPU support:** NVIDIA cards on Windows and Linux (driver installed). AMD cards on Linux (amdgpu driver: temperature, power, fan, VRAM, load). AMD on Windows: hashrate per card via the miner API, sensors show "n/a" because AMD has no simple open interface there. Without any GPU sensors everything else keeps working
- **Miner API (optional):** start `keryx-miner` with `--api-bind 127.0.0.1:4067` and the Sentinel reads the live hashrate per GPU and the real miner version from its local API (`/mmpos`, mmpOS JSON format). The URL can be changed in the settings under "Miner & node". Without the API, hashrate comes from the miner log as before
- **Solo and pool:** in pool mode shares, reject rate and an optional pool API
- **Node:** connection via JSON wRPC (port 24110), DAA score, balance; peers, blocks/s and orphans from the node log. The node address can be changed in the settings under "Miner & node" (e.g. a node on another PC in your home network). No own node, e.g. when pool mining? Tick "I don't run my own node" there – the node warning disappears and network data comes from keryx-labs.com
- **Charts:** hashrate and power draw over the selected range (15 min – 24 h) and a 7-day wallet balance curve, all from the local history
- **Efficiency & costs:** kH/s per watt, GPU power cost per day/month and net profit per day (set your electricity price in the settings)
- **Start file for the miner:** in the settings under "Start file for the miner" you pick the miner folder, AI tier, worker (pool) or node (solo), and the Sentinel writes `start-miner.bat` (Windows) or `start-miner.sh` (Linux) into that folder. It starts your miner (official or Suprnova fork) with the right options, including the stats API the dashboard reads, and starts it again if it stops. The miner itself is not downloaded or changed

</details>

<details>
<summary><b>Earnings, pools and wallet</b></summary>

- **Earnings & pools tab:** an earnings calculator that counts what simple calculators leave out: your AI tier reward (T0 25 % … T8 1200 % from First Contact on, T0 45 % … T7 540 % before), the holder reward bracket, the 20 % service bond that comes back after about 22 h, the pool fee and AI inference rewards. Live values are filled in, every value can be changed to see "what if", and a table shows how full every tier is (its share of all blocks over 1 h, 24 h or 7 days, with a note when a tier is filling up) and what it would pay at your hashrate. Below it the known KRX pools (Suprnova, NeuroPool, NushyPool, Nodvexa, Cryo Pool, KeryxPool, CommunistPool) with fee, payout, minimum payout, expected KRX per day and a ping test; one click makes a pool yours. "Expected vs. received" shows your luck in %, and each pool's live holder bracket is shown when you enter its mining address. All cards and tables use the same per-block formula, so the numbers match everywhere
- **Wallet:** balance straight from the node or an API, value in your chosen currency; measured balance change over 24 h / 7 d (real earnings, not only an estimate)
- **Miner holder reward & inference service:** your reward bracket (5 % … 100 %), holding ratio (balance ÷ 24 h gross production, 240× = full reward since First Contact, 120× before), KRX missing for the next bracket, the bracket ladder, and the 24 h split of your rewards into wallet, escrow, burned, tier reserve and inference – live from the keryx-labs.com explorer, with a local estimate as fallback. Below it your inference service standing: answered and paid requests, misses in a row, strikes and pending burns. Pool miners: enter the pool's mining address in the settings to see the pool's bracket and standing (a pool below 100 % burns part of every block, which all its miners feel). Switch off with the wallet lookup in the settings (Privacy)
- **Trends & projection:** from your recorded history the Sentinel computes the hashrate and GPU-temperature trend over 24 h and projects your earnings from the *measured* wallet change (per day, 30 days, time to your goal). Trends feed the diagnosis too ("hashrate sinking", "temperature creeping up"). No AI involved, just statistics
- **Price & currency:** CoinPaprika (fallback: nonkyc); show balances and earnings in USD (default), EUR or GBP

</details>

<details>
<summary><b>Farm and Keryx Mining OS</b></summary>

- **Farm tab:** watch several rigs from one PC. Enter your other rigs in the settings under "Farm: other rigs" (one per line, `Rig-2 = 192.168.1.21:4067`) and start their miners with `--api-bind 0.0.0.0:4067`. You get rigs online, farm hashrate, GPUs, shares, a farm estimate per day and a farm hashrate chart. Only do this inside your home network and never forward port 4067 in your router
- **Farm control for Keryx Mining OS rigs:** pair a rig once with the code from its screen, then restart/stop/start its miner, reboot it, set power limit, core/memory clock and fans per card, save overclock profiles for several rigs and read its command log – all from the FARM tab. End-to-end encrypted (TLS 1.3 straight to the rig, its certificate pinned) and every command signed with this PC's Ed25519 key; no shell, the rig checks every value. New overclocks run on trial and are undone automatically unless you keep them. Locked behind a control password. See [Farm control](docs/wiki/Farm.md#5-farm-control-keryx-mining-os-rigs)
- **Watchdog on Mining OS rigs:** a miner that hangs at 0 H/s is restarted, a rig whose driver lost a GPU is rebooted (with limits), and you get told

</details>

<details>
<summary><b>Alerts and diagnosis</b></summary>

- **Alerts:** optional Discord/Slack webhook. Messages when the miner or node stops, the GPU exceeds 85 °C, or the hashrate drops (last 10 min vs. the 24 h before, threshold adjustable). Problems must persist ~1 min, repeat hourly, and a "resolved" message follows. Runs in a background thread, no browser needed (the Sentinel must be running)
- **Alerts on your phone and by e-mail:** push messages through the free ntfy app (Android/iPhone, scan a QR code to subscribe), e-mail through your own mail provider (SMTP), and Discord/Slack as before
- **Why your earnings changed and what would bring more:** the EARNINGS & POOLS tab splits the change since the day before into its reasons (network hashrate, KRX price, your hashrate, holder and tier reward) and compares holding more KRX, another tier and less power. Plain arithmetic on this PC, no AI. News about your own tier can come as an alert
- **Alerts per card and per rig:** with several GPUs the webhook names the card that gets too hot or stops hashing; with a farm it reports a rig that stops answering or drops to 0 MH/s, and says when it is back
- **Diagnosis:** a rule-based check (miner/node down, GPU heat, hashrate drop, few peers, orphans, reject rate …) always runs on the SETTINGS & INFO tab. Optionally a language model explains it: point it to a local [Ollama](https://ollama.com) (default `http://localhost:11434`, e.g. `qwen3:8b`) or any OpenAI-compatible endpoint. You can also type your own question (e.g. “Was last night stable?”): the model then gets the last 24 hours of history (2-hour averages) and your wallet change as context. Only anonymized facts are sent; with a local model nothing leaves your PC. One-click setup for Ollama and a model: run `setup-ai.bat` (Windows) or `setup-ai.sh` (Linux) – optional, not needed for the rest. A model on the mining GPU competes with the miner – run it on the CPU or another PC
- **Update radar:** reports new GitHub releases for node, miner and Sentinel itself
- **Report a problem:** one click opens a GitHub issue with version, system info, diagnosis and (after a crash) the error message filled in, anonymized. You see everything before you send it. Developer on Discord: `raran88`
- **Support export:** anonymized ZIP, created locally only

</details>

<details>
<summary><b>AI and gateway</b></summary>

- **AI & Inference:** the website's tier table, tier by VRAM, price calculator, and a live view of how many miners currently serve AI per tier (public read-only endpoint)
- **AI request history:** every AI inference your miner completes is stored with its time (never its content): requests in the last hour, 24 h and 7 days, requests per hour as a chart, and a diagnosis hint when no request came in for hours
- **Every AI request timed:** the moment a request reaches your miner the Sentinel follows it through the log, to about a second: time waiting, time on the GPU, time until the network accepted the answer, and the total. Averages, median, fastest and slowest, how long mining paused for AI, KRX earned per request, audit challenges answered, a chart and a table of the last requests. Failed deliveries and missed audits show up in the diagnosis
- **GATEWAY tab:** status of your local keryx-gateway (online, response time, API key OK), its models with live price per request and how many miners serve each one, and your own requests through it: count and KRX spent today (with your daily limit as a bar), answer times and a short log. Plus step-by-step setup. Only the free routes `/healthz` and `/v1/models` are read
- **Ask Keryx AI:** ask the Keryx network's AI models from the dashboard through the official [keryx-gateway](https://github.com/Keryx-Labs/keryx-gateway) running on your PC (URL `http://127.0.0.1:8788`, model `auto` follows the tier you pick). Each answer shows its real cost in KRX, the request transaction and web sources; the same question within 10 minutes is not paid twice. The gateway holds its own wallet – the Sentinel never handles private keys

</details>

<details>
<summary><b>Look, languages, phone and updates</b></summary>

- **Start-up like a PC:** a KERYX NODE OS boot screen, a lock screen with clock and date and an automatic sign-in lead to the desktop – once per start, click or press any key to skip. Not shown when the animation is switched off
- **Desktop look:** tabs live in a taskbar at the bottom with a clock tray, the start button at the bottom left opens a small menu, and the dashboard runs in its own window. The small animations pause by themselves after 20 s without mouse or keyboard, so a dashboard left open on a mining rig costs next to no GPU time; the "Animation" switch in the menu turns them off completely. While the window is hidden or minimized it reads nothing at all; recording and alerts run in the background either way, so on a single-GPU rig you can also simply close the window
- **Languages:** English, Deutsch, Русский and 中文 – pick yours in the menu at the bottom left. All texts, alerts and the diagnosis switch over, and the diagnosis AI answers in the chosen language. The first start follows your system language. Technical terms such as hashrate, node and wallet stay as they are. Translations live in `i18n.py` – corrections from native speakers are welcome
- **Open on your phone (HTTPS):** the settings show the dashboard address in your home network with a QR code – watch everything from your phone, tablet or laptop in the same Wi-Fi while the window on the mining PC stays closed. Other devices connect encrypted over `https://<PC>:8443`; the dashboard itself only listens on the PC. The browser warns once because a home network has no official certificate – compare the fingerprint shown in the settings and continue
- **One-click update (standalone program):** when a new Sentinel release is out, the update banner gets an "Update now" button. It downloads the zip for your system from the GitHub release and only installs it if it matches the release's **signed** checksum list (Ed25519 signature made offline by the maintainer, public key built into the program; a hacked GitHub account alone cannot ship an update). Anything that does not match is deleted and nothing changes. Then it replaces the program files and restarts – your settings and history stay. Running from source? Use `git pull` as before

</details>

## Installation

The dashboard opens in its own app-style window (no tabs or address bar) if Microsoft Edge or Chrome/Chromium is installed, otherwise in your default browser. Set the environment variable `KERYX_BROWSER_TAB=1` to get a normal browser tab. Keep the start window open – closing it stops the Sentinel, the history recording and the alerts.

Requires Python 3.10 or newer. Works on Windows and Linux (developed on Windows; GPU stats need an NVIDIA driver).

**Windows installer:** double-click `install.bat` once. It asks where to install (Enter keeps the current folder, a typed path or `?` for a folder picker copies everything there), installs Python if it is missing (via winget), sets up the packages and puts a shortcut on your desktop. Afterwards start the dashboard with the shortcut.

**Linux installer:** run `bash install.sh` once (or `bash install.sh /path/to/folder`). It asks where to install, checks Python, sets up the packages and adds an entry to your application menu.

**Or:** double-click `start.bat` (Windows) or run `bash start.sh` (Linux/macOS). It creates a private Python environment, installs the packages and starts the dashboard.

Manual:

```
pip install -r requirements.txt
python run_sentinel.py
```

The dashboard opens at http://localhost:8501. `python app.py` starts it without opening a window, for a rig without a screen.

Keep all files and folders of the download together. Your settings (`sentinel_state.json`) and history (`keryx_data.db`) are created next to `run_sentinel.py` and are not copied when you reinstall into another folder.

## Setup

1. Pick your language in the menu at the bottom left, open the **SETTINGS & INFO** tab and enter your **wallet address** (`keryx:...`).
2. Pick your **miner build** (Suprnova fork or official) and enter its version (e.g. 0.18.4 for the fork, 0.6.3 for the official miner) so the update check and the diagnosis compare against the right releases. **First Contact** (mainnet DAA 189,350,000, about 26 December 2026, 14:00 UTC) needs node **v1.7.0 or newer**, older nodes are disconnected, and the miner release made for it (check your miner's release page). The Sentinel (0.32.0+) switches tiers, prices and holder brackets by itself at that DAA score.
3. If the logs are not found, set their paths via environment variables (see below).
4. The node must run with wRPC enabled (`ws://127.0.0.1:24110`) and, for the balance, with the UTXO index. Node on another PC or no own node at all: set it in the settings under "Miner & node".

Your inputs are stored locally in `sentinel_state.json`, the history in `keryx_data.db`. Do not share either file.

## Pool mining

Switch the mining mode in the settings to **Pool** and pick your pool under **Your pool**: server and fee are filled in (for pools that do not publish their server in a readable form, copy it from the pool website). The **Earnings & pools** tab compares all pools and measures their ping from your PC. You can paste your pool login (`keryx:ADDRESS.worker`) as the wallet address; the worker name is ignored. Shares and the reject rate are read from the miner log.

## Environment variables (optional)

<details>
<summary><b>Show all variables</b></summary>

| Variable | Meaning |
|---|---|
| `KERYX_WALLET` | default wallet address |
| `KERYX_MINER_LOG` / `KERYX_NODE_LOG` | path to `keryx-miner.log` / `keryx.log`; only needed if the Sentinel does not find the logs of the running miner and node itself |
| `KERYX_NODE_WS` | default wRPC address of the node (`ws://127.0.0.1:24110`); can also be changed in the settings under "Miner & node" |
| `KERYX_OFFLINE` | `1` switches off all online lookups (price, Keryx network data, wallet balance, update check), see [PRIVACY.md](PRIVACY.md) |
| `KERYX_MINER_VERSION` / `KERYX_NODE_VERSION` | local versions for the update radar |
| `KERYX_MINER_REPO` / `KERYX_NODE_REPO` | GitHub repos for the update radar |
| `KERYX_POOL_API` | pool API URL, `{address}` is replaced |
| `KERYX_PAPRIKA_URL` / `KERYX_PRICE_URL` / `KERYX_FX_URL` | price and exchange-rate sources (`{code}` in the FX URL is the target currency) |
| `KERYX_TIER_SHARE_URL` | Block share per tier (default `https://keryx-labs.com/api/v1/stats/tier-share?period={period}`) |
| `KERYX_TIER_RESERVE_URL` | State of the tier reserve (default `https://keryx-labs.com/api/v1/tier-reserve`) |
| `KERYX_PROVIDERS_URL` | AI providers endpoint (default `https://keryx-labs.com/api/v1/ai/providers`) |
| `KERYX_WEBHOOK` | Discord/Slack webhook URL for alerts (or enter it in the settings) |
| `KERYX_AI_URL` | URL of the AI gateway for the “Ask Keryx AI” tab |
| `KERYX_PORT` | port of the dashboard on this PC (default `8501`) |
| `KERYX_BROWSER_TAB` / `KERYX_NO_WINDOW` | `1` opens a normal browser tab / opens nothing |
| `KERYX_DB` | path of the history database |

Linux/macOS: `KERYX_NODE_LOG=/path/keryx.log python run_sentinel.py`

Windows (PowerShell): `$env:KERYX_NODE_LOG="D:\path\keryx.log"; python run_sentinel.py`

</details>

## Known limitations

This is an early community beta. What has been tested and what has not:

- **Tested on real hardware:** Windows, NVIDIA GPU, solo mining with `keryx-miner-supr` and a local node.
- **Tested with simulated data only:** pool mode, Linux, several GPUs, AMD GPUs under Linux, the farm view with several rigs, `install.bat` / `install.sh` and the optional AI explanations. Feedback from real setups is very welcome.
- **AMD under Windows:** hashrate per card via the miner API only; temperature, power and VRAM show "n/a".
- **Logs:** hashrate, peers, orphans and shares are read from the miner and node logs. If a log format changes, values can be missing or wrong.
- **Thresholds:** the limits used by the diagnosis and alerts (heat, hashrate drop, reject rate, orphans) are estimates and may need tuning.
- **Network hashrate** is a rough estimate (formula unverified for Keryx).
- **History and alerts** only work while the Sentinel is running.
- **Ask Keryx AI** was tested against a simulated keryx-gateway; real paid requests depend on your gateway wallet.

Found a problem? Please open an issue and, if you can, attach the anonymized support export (SETTINGS & INFO → Support export), or use the **🐞 Report a problem on GitHub** button in the tool. Developer on Discord: `raran88`.

## Notes

- Network hashrate and network share are estimates (formula unverified for Keryx).
- The per-request price draft comes from the Keryx Discord and is not an official tariff.
- Price data: Powered by [CoinPaprika](https://coinpaprika.com/coin/krx-keryx).
- Warnings and history only work while the Sentinel is running.
- `wrpc_test.py` checks the connection to the node (enter your address at the top of the file).

## For contributors and maintainers

<details>
<summary><b>Project layout</b></summary>

- `run_sentinel.py` – starts the server and opens the window; `app.py` – the same without a window
- `sentinel/web/` – the dashboard: `server.py` (FastAPI, live values over a WebSocket), one Python file per group of tabs, and `static/` with the page itself (plain HTML, CSS and JavaScript modules, no build step, no outside requests)
- `sentinel/service.py` – what runs in the background: history, alerts, farm, HTTPS for phones
- `streamlit/` – not the Streamlit package: a tiny stand-in so that Keryx Mining OS rigs up to 0.5, which still start the Sentinel with the old command, get the new dashboard
- `sentinel/core.py` – configuration, language switch `T()`, privacy switches, saved settings, `APP_VERSION`
- `sentinel/sources.py` – price, keryx-labs.com explorer and live stream, node wRPC, GitHub releases, miner and pool APIs
- `sentinel/hardware.py` – GPU sensors (NVIDIA, AMD on Linux)
- `sentinel/monitor.py` – log parsers, SQLite history, alerts, farm poller
- `sentinel/control.py` – farm control: pairing, signed commands to Keryx Mining OS rigs, control password, overclock profiles
- `sentinel/lan_https.py` – HTTPS gateway for phones and other PCs (port 8443)
- `sentinel/notify.py` – push (ntfy) and e-mail alerts
- `sentinel/pools.py` – known KRX pools and the ping test
- `sentinel/calc.py` – earnings calculator (tier reward, holder bracket, service bond, pool fee)
- `sentinel/holder.py` – holder reward bracket
- `tests/` – tests (`python -m unittest discover -s tests`)
- `sentinel/assist.py` – Ask Keryx AI client, issue link, anonymizer, rule-based diagnosis and diagnosis AI
- `i18n.py` – all translations (English is the source text)

</details>

<details>
<summary><b>Building the standalone program</b></summary>

`python build_exe.py` (after `pip install -r requirements.txt pyinstaller`) builds the program for the system you are on. GitHub Actions (`.github/workflows/build.yml`) does it for Windows and Linux whenever a release is published and attaches the ZIPs to it.

</details>

<details>
<summary><b>Releasing an update</b></summary>

The dashboard checks GitHub for newer releases of itself. To announce an update to everyone:

1. Raise `APP_VERSION` in `sentinel/core.py` (e.g. `0.9.1`) and upload the changed files.
2. On GitHub create a **Release** with a higher tag (e.g. `v0.9.1`). GitHub builds the Windows and Linux ZIPs and attaches them. Users then see an "UPDATE AVAILABLE" banner within about an hour.
3. Sign it on your own computer with the release signing key (the same one as for the [Keryx Mining OS](https://github.com/neuralmarscore/keryx-mining-os)): `python sign-release.py sentinel v0.9.1` (the tool is in that repository under `tools/`).
4. Upload the three files from `dist/sentinel-0.9.1/` (`SHA256SUMS`, `SHA256SUMS.sig`, `keryx-node-sentinel-0.9.1.tar.gz`) to the release.

Until step 4 is done, "Update now" says the release is not signed yet and Mining OS rigs keep their current Sentinel. A release that is not signed with the right key, or whose files were changed, is refused.

Plain commits without a release do not trigger the banner.

</details>

<details>
<summary><b>Forking</b></summary>

Forks are welcome (GPL-3.0, see [License](#license)), under a name and logo of their own (see the [name and logo policy](TRADEMARK.md)). The one-click update only installs releases signed with the key built into `sentinel/signing.py`, so a fork cannot ship updates to users of this program, and this project's updates never replace a fork. For working one-click updates in your fork: make your own key with `python sign-release.py keygen` (tool in the [Keryx Mining OS](https://github.com/neuralmarscore/keryx-mining-os) repository under `tools/`), put your public key into `RELEASE_KEY_PEM` in `sentinel/signing.py`, set `KERYX_SENTINEL_REPO` (or `SENTINEL_REPO` in `sentinel/sources.py`) to your repository, and sign your releases as described above.

</details>

## Privacy

Everything runs on your computer: no account, no telemetry, no private keys. The few online lookups (price, Keryx network data, wallet balance, update check) are listed in [PRIVACY.md](PRIVACY.md) and can each be switched off in the settings.

## License

GNU GPL v3 – Copyright (c) 2026 raran88. See the [LICENSE](LICENSE) file. You may use, change and share this program, also commercially. If you pass on a changed version, it must stay under the GPL with its source code open, keep the copyright notices and say that it was changed. There is no warranty. Additional terms and the licenses of bundled parts: [NOTICE.md](NOTICE.md).

The license covers the code, not the name: a changed version needs a name and logo of its own, see the [name and logo policy](TRADEMARK.md).

Versions up to 0.36.1 were published under the MIT License, and those copies stay under it.
