# Troubleshooting & FAQ

[← Wiki home](Home.md) · [🇩🇪 Deutsch](de/Troubleshooting.md)

The **Data sources** list at the bottom of **SETTINGS & INFO** shows for every value where it comes from and whether it works. Look there first.

## “Miner log not found” / hashrate shows –

The Sentinel finds `keryx-miner.log` and the node's `keryx.log` by itself while the miner and the node run on the same PC, also after an update into a new folder. If that does not work, set the environment variable `KERYX_MINER_LOG` to its full path. Easier: start the miner with `--api-bind 127.0.0.1:4067` – then the hashrate comes from the miner API.

## Hashrate shows 0 right after starting the miner

Normal. After a start the miner first downloads its AI model (minutes to hours, from a few GB up to more than 100 GB for the top tier) and shows 0 hash/s while preparing.

## “Node not reachable via wRPC”

The node must run with wRPC enabled on port 24110 (`ws://127.0.0.1:24110`). For the balance from the node it also needs the UTXO index. Check with `wrpc_test.py` (Python version).

- **Node on another PC:** enter its address in **SETTINGS & INFO** → **Miner & node** (e.g. `ws://192.168.1.20:24110`) and start that node with `--rpclisten-json=0.0.0.0:24110`. Only inside your home network – never forward this port in your router.
- **No own node** (e.g. pool mining): tick "I don't run my own node" there. The warning disappears; network data then comes from keryx-labs.com.

## GPU values show “n/a”

- NVIDIA: install or update the NVIDIA driver. The official keryx-miner needs driver 595 or newer.
- AMD under Linux: needs the normal `amdgpu` driver; values come from `/sys/class/drm`.
- AMD under Windows: not supported for sensors (no simple open interface). The hashrate per card still comes via the miner API.

## A rig in the farm shows “Not answering”

- Is its miner started with `--api-bind 0.0.0.0:4067`?
- Does `http://RIG-IP:4067/mmpos` open in a browser on the Sentinel PC?
- Windows firewall on the rig: allow port 4067 for the private network.
- Did the rig get a new IP address? Give it a fixed one in your router.

## Wallet balance shows 0

Check the address (starts with `keryx:`). If you switched off “Wallet balance via keryx-labs.com”, the balance comes from your node – then the node needs the UTXO index.

## Rewards arrive late / wallet history looks wrong

20 % of every block reward is a service bond locked for about 22 hours. New payout addresses also start with about 14 hours of probation at the tier 0 rate. Short periods can therefore look off; look at 7 days.

## Windows says “Windows protected your PC”

The program is not code-signed yet. See [Installation](Installation.md#windows-warning-windows-protected-your-pc).

## The screen goes darker for a moment

Fixed since v0.20. Update to the latest version.

## An error message instead of the dashboard

Click **🐞 Report a problem on GitHub** right below it. The error and system info are filled in for you (anonymized). You see everything before you send it.

## Where is my data?

`sentinel_state.json` (settings) and `keryx_data.db` (history) next to the program. Do not share them. For support use the anonymized ZIP: **SETTINGS & INFO** → **Support export**.

## Still stuck?

[Open an issue](https://github.com/neuralmarscore/keryx-node-sentinel/issues) or write to **raran88** on Discord.
