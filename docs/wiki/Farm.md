# Farm: several rigs

[← Wiki home](Home.md) · [🇩🇪 Deutsch](de/Farm.md)

Install the Sentinel on **one** PC (it can be one of your rigs). It asks the miner API of every other rig every 15 seconds over your home network. The other rigs do not need the Sentinel.

## 1. On every other rig: open the miner API

Start the miner with:

```
--api-bind 0.0.0.0:4067
```

`0.0.0.0` means the API answers other PCs in your network, not only the rig itself.

> ⚠️ **Only inside your home network.** Never forward port 4067 in your router. If your rigs run Windows, allow port 4067 in the Windows firewall for the **private** network only.

Test it from the Sentinel PC in a browser: `http://192.168.1.21:4067/mmpos` (use the IP of your rig). You should see a short JSON text with `hash`.

## 2. In the Sentinel: enter the rigs

**SETTINGS & INFO** → **Farm: other rigs** → one rig per line:

```
Rig-2 = 192.168.1.21:4067
Rig-3 = 192.168.1.22:4067
Garage = 192.168.1.30
```

- `name = address`. The name is up to you.
- Port `4067` and `/mmpos` are added automatically when you leave them out.
- Lines starting with `#` are ignored.
- **Include this PC** adds the PC the Sentinel runs on as “This PC”.

Tip: give your rigs fixed IP addresses in your router (DHCP reservation), so the list keeps working.

## 3. The FARM tab

| Column / card | Meaning |
|---|---|
| Status | 🟢 Online · 🟠 0 MH/s · 🔴 Not answering / miner not running |
| Hashrate | Total of the rig, from its miner API |
| GPUs | Number of cards the miner uses |
| Accepted / Rejected | Shares since the miner started (rejected includes invalid) |
| Last answer | When the rig last answered |
| Rigs online | Answering rigs / all rigs |
| Estimate / day (farm) | Network share of the whole farm × blocks per second × block reward. Rough estimate; needs network data |

The farm hashrate chart stores one point per minute.

## 4. Alerts

With [alerts](Alerts.md) (phone, e-mail or Discord) you also get a message when a rig stops answering or drops to 0 MH/s, and another one when it is back.

## 5. Farm control (Keryx Mining OS rigs)

Rigs that run [Keryx Mining OS](https://github.com/neuralmarscore/keryx-mining-os) 0.3.0 or newer can be steered from here, not only watched.

**Once: control password.** In the **FARM** tab, under **Farm control**, set a control password (8+ characters). Anyone in your home network can open the dashboard, only you can steer the rigs. After a restart of the Sentinel (or on another device) you unlock it with the password.

**Pair a rig.** The rig's screen shows a line **Control** with its address and a pairing code like `K7M2Q-XP9RT` (new every 10 minutes; over SSH: `sudo keryx-control code`). Under **Farm control** enter the address (e.g. `192.168.1.21`) and the code, press **Pair**. The rig now appears in the RIGS list with a 🔒 and gets a **FARM CONTROL** panel:

| What | How |
|---|---|
| Miner | Restart · Stop · Start |
| Reboot | Tick “Really reboot”, then press the button |
| Overclock per card | Power limit (W), core clock and memory clock (MHz, locked to that value), fan (%). 0 = driver default. **Try it** runs the values on trial (1–10 minutes); **Keep the new overclock** makes them permanent, otherwise the rig undoes them. It also undoes them earlier when a card reaches 87 °C, the GPU driver fails or the miner stops |
| Overclock profiles | Save values under a name and try them on several rigs at once (same values for every card) |
| Watchdog | On by default: restarts a miner that hashed and then hangs at 0 H/s (after 10 minutes, at most 3× per hour) and reboots the rig when the driver loses a GPU (at most once an hour). Every step goes to your [alerts](Alerts.md) |
| Command log | Every command with time, sender and result, kept on the rig |

**How it is protected.** TLS 1.3 straight from this PC to the rig, no server in between; the rig's certificate is pinned at pairing. Pairing proves both sides know the code and saw the same certificate, so someone in between is noticed. Every command (also status requests) is signed with this PC's Ed25519 key over the rig's fingerprint, a growing counter, the command and its values: changed or replayed commands are refused. There is no shell: the rig only knows this fixed list and checks every value against what the card allows.

Remove a pairing: **Forget** in the FARM tab, or on the rig `sudo keryx-control unpair <name>`. Undo all overclocks on the rig: `sudo keryx-control reset-oc`. Never forward port 4443 in your router.

## Limits

- Temperatures of other rigs show only if their miner API reports them.
- The Sentinel must keep running on the farm PC for history and alerts.
