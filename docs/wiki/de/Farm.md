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

**EINSTELLUNGEN & INFO** → **Farm: weitere Rigs** → ein Rig pro Zeile:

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

Mit [Alarmen](Alerts.md) (Handy, E-Mail oder Discord) bekommst du auch eine Nachricht, wenn ein Rig nicht mehr antwortet oder auf 0 MH/s fällt, und eine weitere, wenn es wieder läuft.

## 5. Farm-Steuerung (Keryx-Mining-OS-Rigs)

Rigs mit [Keryx Mining OS](https://github.com/neuralmarscore/keryx-mining-os) 0.3.0 oder neuer kannst du von hier aus steuern, nicht nur ansehen.

**Einmalig: Steuer-Passwort.** Im Reiter **FARM** unter **Farm-Steuerung** ein Steuer-Passwort festlegen (mindestens 8 Zeichen). Jeder in deinem Heimnetz kann das Dashboard öffnen, steuern kannst nur du. Nach einem Neustart des Sentinel (oder auf einem anderen Gerät) entsperrst du es mit dem Passwort.

**Rig koppeln.** Auf dem Bildschirm des Rigs steht eine Zeile **Control** mit seiner Adresse und einem Kopplungscode wie `K7M2Q-XP9RT` (alle 10 Minuten neu; per SSH: `sudo keryx-control code`). Unter **🛡 Farm-Steuerung** Adresse (z. B. `192.168.1.21`) und Code eintragen, **Koppeln** drücken. Das Rig erscheint dann in der Liste RIGS mit 🔒 und bekommt ein Feld **FARM-STEUERUNG**:

| Was | Wie |
|---|---|
| Miner | Neu starten · Stoppen · Starten |
| Neustart | „Wirklich neu starten“ ankreuzen, dann den Knopf drücken |
| Übertaktung pro Karte | Power-Limit (W), Kern- und Speichertakt (MHz, fest auf diesen Wert), Lüfter (%). 0 = Treiber-Standard. **Ausprobieren** lässt die Werte auf Probe laufen (1–10 Minuten); **Neues OC behalten** macht sie dauerhaft, sonst nimmt das Rig sie zurück. Früher zurückgenommen wird auch, wenn eine Karte 87 °C erreicht, der GPU-Treiber ausfällt oder der Miner stoppt |
| OC-Profile | Werte unter einem Namen speichern und auf mehreren Rigs gleichzeitig ausprobieren (gleiche Werte für jede Karte) |
| Watchdog | Standardmäßig an: startet einen Miner neu, der lief und dann bei 0 H/s hängt (nach 10 Minuten, höchstens 3× pro Stunde), und startet das Rig neu, wenn der Treiber eine GPU verliert (höchstens einmal pro Stunde). Jeder Schritt geht an deine [Alarme](Alerts.md) |
| Befehlsprotokoll | Jeder Befehl mit Zeit, Absender und Ergebnis, gespeichert auf dem Rig |

**So ist es geschützt.** TLS 1.3 direkt von diesem PC zum Rig, kein Server dazwischen; das Zertifikat des Rigs wird beim Koppeln festgehalten. Beim Koppeln beweisen beide Seiten, dass sie den Code kennen und dasselbe Zertifikat sehen – jemand dazwischen fällt auf. Jeder Befehl (auch Statusabfragen) wird mit dem Ed25519-Schlüssel dieses PCs signiert, über den Fingerabdruck des Rigs, einen wachsenden Zähler, den Befehl und seine Werte: veränderte oder wiederholte Befehle werden abgelehnt. Es gibt keine Shell: Das Rig kennt nur diese feste Liste und prüft jeden Wert gegen das, was die Karte erlaubt.

Kopplung entfernen: **Entfernen** im Reiter FARM oder auf dem Rig `sudo keryx-control unpair <name>`. Alle Übertaktungen auf dem Rig zurücknehmen: `sudo keryx-control reset-oc`. Port 4443 nie im Router freigeben.

## Grenzen

- Temperaturen anderer Rigs erscheinen nur, wenn ihre Miner-API sie meldet.
- Für Verlauf und Alarme muss der Sentinel auf dem Farm-PC weiterlaufen.
