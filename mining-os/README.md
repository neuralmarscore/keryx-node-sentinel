# Keryx Mining OS: stage 1 (test version)

This turns a plain **Ubuntu 22.04 / 24.04** PC with NVIDIA cards into a headless Keryx mining rig. You watch it from your phone or any PC in your home network with **Node Sentinel**.

Stage 1 is an install script. A bootable USB image comes later, built on top of it.

## What it does

- **Checks the NVIDIA driver.** If none is installed, it offers to install Ubuntu's recommended driver.
- **Setup wizard:**
  - wallet address (public address only, never a seed phrase)
  - rig name
  - mining mode: pool, solo with a node in your network, or solo with a node on this rig
  - AI model tier
  - auto-update on or off
- **Downloads the miner** ([keryx-miner-supr](https://github.com/ocminer/keryx-miner-supr)) straight from its **official GitHub release**:
  - It picks the `modern` build for RTX 20 and newer cards, and the `legacy` build for older cards.
  - It verifies the SHA-256 checksum before using the download. If no checksum is published, the miner is not installed.
  - The miner itself is not bundled or modified.
- **Runs the miner as a service.** It starts on boot, restarts if it crashes, and is stopped cleanly with SIGINT.
- **Installs Node Sentinel** as a dashboard on port **8501**. Your wallet and node are already filled in, and a QR code is shown at the end.
- **Updates:**
  - It checks every 6 hours. With auto-update on, a new miner is installed automatically.
  - If the new miner doesn't start, the rig **rolls back** to the previous version on its own, and skips that version.
- **Miner profile.** Start arguments, download names and the API address live in `miner-profile.json`. When the miner changes, only that file is updated online, and every rig picks it up on the next check. No reinstall is needed.

## Install

```bash
# copy the folder to the rig (USB stick, scp, ...), then:
cd keryx-mining-os
sudo bash install.sh
```

When it finishes, scan the QR code or open `http://<rig-ip>:8501`.

On the first start, the miner downloads its AI model, which is several GB. That takes a while. Shares come after that.

## Everyday commands

| What | Command |
|---|---|
| Status and versions | `keryx-update status` |
| Look for a new miner | `keryx-update check` |
| Update now | `sudo keryx-update install` |
| Go back to the previous miner | `sudo keryx-update rollback` |
| Change settings | `sudo keryx-setup && sudo systemctl restart keryx-miner` |
| Miner log | `tail -f /var/lib/keryx/logs/keryx-miner.log` |
| Services | `systemctl status keryx-miner keryx-sentinel` |
| Remove again | `sudo bash uninstall.sh` (add `--all` to also delete models and history) |

## Where things live

| Path | What |
|---|---|
| `/etc/keryx/rig.json` | your settings |
| `/opt/keryx/miner/versions/<ver>` | installed miner versions; `current` points to the active one |
| `/opt/keryx/sentinel` | Node Sentinel |
| `/var/lib/keryx/models` | AI models (they survive miner updates) |
| `/var/lib/keryx/logs` | logs, rotated daily |
| `/var/lib/keryx/update.json` | result of the last update check |

## Notes

- **Solo mode:**
  - The miner talks gRPC to a `keryxd` node on port 22110.
  - Sentinel uses wRPC on port 24110.
  - Stage 1 does not install the node itself, because there is no official Linux build yet. It can use a node in your network, or one that is already running on the rig.
- **Firewall:** if you use `ufw`, allow port 8501 from your home network only. Never forward it to the internet.
- **License:** keryx-miner-supr is © ocminer / Suprnova under its own license. Running it is allowed. This script only downloads and starts the official release.

Feedback and bugs: https://github.com/neuralmarscore/keryx-node-sentinel/issues
