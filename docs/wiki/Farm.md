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

Start menu → **🏭 Farm: other rigs** → one rig per line:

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

With a [webhook](Alerts.md) you also get a message when a rig stops answering or drops to 0 MH/s, and another one when it is back.

## Limits

- Temperatures of other rigs show only if their miner API reports them.
- The Sentinel must keep running on the farm PC for history and alerts.
