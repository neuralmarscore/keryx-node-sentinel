# Installation

[← Wiki home](Home.md) · [🇩🇪 Deutsch](de/Installation.md)

## Option 1: ready-made program (recommended)

No Python needed.

1. Open the [Releases page](https://github.com/neuralmarscore/keryx-node-sentinel/releases) and download
   - `KeryxNodeSentinel-windows.zip` for Windows, or
   - `KeryxNodeSentinel-linux.zip` for Linux.
2. Unpack the ZIP into a folder of its own, for example `C:\KeryxSentinel` or `~/keryx-sentinel`.
3. Start `KeryxNodeSentinel.exe` (Windows) or `KeryxNodeSentinel` (Linux).

Not sure where your ZIP came from? [Is my Sentinel genuine?](Genuine.md)

The dashboard opens in its own window. **Keep the small start window open** – closing it stops the Sentinel, the history recording and the alerts.

Your settings (`sentinel_state.json`) and history (`keryx_data.db`) are stored next to the program. Keep that folder when you update, and do not share these two files.

### Windows warning “Windows protected your PC”

The program is not code-signed yet, so Windows SmartScreen or your antivirus may warn you. If you downloaded it from the official Releases page, click **More info → Run anyway**. If you prefer, use option 2: there you can read every line of the code. See also the [code signing policy](../../CODE_SIGNING_POLICY.md).

## Option 2: Python version

Needs Python 3.10 or newer.

- **Windows:** double-click `install.bat` once. It asks for a folder, installs Python if needed, sets everything up and puts a shortcut on your desktop.
- **Linux:** run `bash install.sh` once. It adds an entry to your application menu.
- **Without installer:** `start.bat` (Windows) or `bash start.sh` (Linux) creates a private Python environment and starts the dashboard.

Manual:

```
pip install -r requirements.txt
python run_sentinel.py
```

## Updating

When a new version is out, the dashboard shows **UPDATE AVAILABLE** at the top. In the ready-made program press **Update now**. Or do it by hand: download the new ZIP and unpack it **into the same folder** (overwrite the old files). Your settings and history stay.

## Uninstalling

The Sentinel makes no entries in the Windows registry and installs no service.

1. Close the small start window, so that the Sentinel stops.
2. Want to keep your settings and history? Copy `sentinel_state.json` and `keryx_data.db` somewhere else first.
3. Delete the folder of the Sentinel. This also deletes your settings, history, keys and certificates.
4. Only with the installer (option 2): delete the shortcut "Keryx Node Sentinel" on your desktop (Windows), or `~/.local/share/applications/keryx-node-sentinel.desktop` (Linux).

Python and Ollama, if the installer or `setup-ai` put them there for you, are programs of their own. Remove them the usual way for your system (Windows: Settings → Apps) if nothing else needs them.

## What the Sentinel needs

| For | You need |
|---|---|
| Hashrate, blocks, AI requests | The miner log `keryx-miner.log` (found automatically in the usual places) or the miner API |
| Node status, DAA score, balance | The Keryx node running with wRPC on `ws://127.0.0.1:24110` (balance: node started with UTXO index) |
| GPU temperature, power, VRAM | NVIDIA card with driver, or AMD card under Linux |
| Price, network data, update check | Internet (each lookup can be switched off, see [PRIVACY.md](../../PRIVACY.md)) |

Next: [First start](First-start.md)
