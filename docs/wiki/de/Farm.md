# Farm: mehrere Rigs

[← Wiki-Start](Home.md) · [🇬🇧 English](../Farm.md)

Installiere den Sentinel auf **einem** PC (das kann auch eines deiner Rigs sein). Er fragt alle 15 Sekunden die Miner-API jedes anderen Rigs über dein Heimnetz ab. Auf den anderen Rigs brauchst du den Sentinel nicht.

## 1. Auf jedem anderen Rig: Miner-API öffnen

Starte den Miner mit:

```
--api-bind 0.0.0.0:4067
```

`0.0.0.0` heißt: Die API antwortet auch anderen PCs in deinem Netz, nicht nur dem Rig selbst.

> ⚠️ **Nur im Heimnetz.** Gib Port 4067 nie im Router frei. Laufen deine Rigs mit Windows, erlaube Port 4067 in der Windows-Firewall nur für das **private** Netzwerk.

Teste es vom Sentinel-PC aus im Browser: `http://192.168.1.21:4067/mmpos` (mit der IP deines Rigs). Du solltest einen kurzen JSON-Text mit `hash` sehen.

## 2. Im Sentinel: Rigs eintragen

Startmenü → **🏭 Farm: weitere Rigs** → ein Rig pro Zeile:

```
Rig-2 = 192.168.1.21:4067
Rig-3 = 192.168.1.22:4067
Garage = 192.168.1.30
```

- `Name = Adresse`. Den Namen wählst du selbst.
- Port `4067` und `/mmpos` werden automatisch ergänzt, wenn du sie weglässt.
- Zeilen, die mit `#` beginnen, werden ignoriert.
- **Diesen PC mitzählen** nimmt den PC, auf dem der Sentinel läuft, als „Dieser PC“ mit auf.

Tipp: Gib deinen Rigs im Router feste IP-Adressen (DHCP-Reservierung), dann bleibt die Liste gültig.

## 3. Der Reiter FARM

| Spalte / Karte | Bedeutung |
|---|---|
| Status | 🟢 Online · 🟠 0 MH/s · 🔴 Antwortet nicht / Miner läuft nicht |
| Hashrate | Summe des Rigs, aus seiner Miner-API |
| GPUs | Anzahl Karten, die der Miner nutzt |
| Akzeptiert / Abgelehnt | Shares seit dem Miner-Start (abgelehnt enthält ungültige) |
| Letzte Antwort | Wann das Rig zuletzt geantwortet hat |
| Rigs online | Antwortende Rigs / alle Rigs |
| Schätzung / Tag (Farm) | Netzwerkanteil der ganzen Farm × Blöcke pro Sekunde × Blockbelohnung. Grobe Schätzung; braucht Netzwerkdaten |

Der Farm-Verlauf speichert einen Punkt pro Minute.

## 4. Alarme

Mit einem [Webhook](Alerts.md) bekommst du auch eine Nachricht, wenn ein Rig nicht mehr antwortet oder auf 0 MH/s fällt, und eine weitere, wenn es wieder läuft.

## Grenzen

- Temperaturen anderer Rigs erscheinen nur, wenn ihre Miner-API sie meldet.
- Für Verlauf und Alarme muss der Sentinel auf dem Farm-PC weiterlaufen.
