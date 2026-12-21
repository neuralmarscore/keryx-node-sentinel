# Erster Start

[← Wiki-Start](Home.md) · [🇬🇧 English](../First-start.md)

Beim allerersten Start siehst du einen kurzen Datenschutz-Hinweis. Klick auf **Verstanden**.

## Die Einstellungen

Alle Einstellungen findest du im Reiter **EINSTELLUNGEN & INFO**, dem letzten in der Taskleiste. Das runde Logo unten links öffnet ein kleines Menü mit der Sprache, dem Schalter für die Animation und dem Weg zu den Einstellungen. Alles, was du einträgst, wird automatisch gespeichert.

## 1. Sprache

Im Menü unten links oder in den Einstellungen unter **Allgemein**: **English, Deutsch, Русский, 中文**. Beim ersten Start wird die Systemsprache genommen. Alle Texte, Alarme und die Diagnose werden umgestellt; Fachbegriffe wie Hashrate, Node und Wallet bleiben so.

## 2. Wallet-Adresse

Trag deine Adresse ein, sie beginnt mit `keryx:`. Pool-Miner können ihren Pool-Login (`keryx:ADRESSE.rig01`) einfügen – der Worker-Name wird ignoriert.

Das Guthaben kommt von der keryx-labs.com-API oder, wenn du das abschaltest, von deiner eigenen Node.

## 3. Mining-Modus

- **Solo:** Du minest gegen deine eigene Node; Blöcke und Treuhand kommen aus dem Miner-Log.
- **Pool:** zum Beispiel Suprnova. Trag die Pool-Gebühr ein (Suprnova: 1 %) und optional eine Pool-API-URL für ausstehende und ausgezahlte Beträge.

## 4. Miner-Version

Wähle **Suprnova-Fork (keryx-miner-supr)** oder **Offiziell (keryx-miner)** und trag die Version ein (zum Beispiel 0.18.4 beim Fork, 0.6.3 beim offiziellen Miner). Das nutzt der Update-Check und die Diagnose. Mit eingeschalteter Miner-API wird die echte Version automatisch gelesen.

## 5. Miner-API (empfohlen)

Starte deinen Miner mit `--api-bind 127.0.0.1:4067`. Dann liest der Sentinel die Live-Hashrate **pro GPU** und die Miner-Version. Ohne API kommt alles wie bisher aus dem Miner-Log.

## 6. Optionale Extras

| Einstellung | Was sie macht | Seite |
|---|---|---|
| Währung, Strompreis | Werte in USD, EUR oder GBP; Stromkosten und Nettogewinn pro Tag | – |
| Farm | Deine anderen Rigs beobachten | [Farm](Farm.md) |
| Alarme | Push aufs Handy (ntfy), E-Mail oder Discord/Slack bei Problemen | [Alarme](Alerts.md) |
| Farm-Steuerung (Reiter FARM) | Keryx-Mining-OS-Rigs steuern (Miner, Neustart, Übertaktung, Watchdog) | [Farm](Farm.md) |
| Diagnose-KI | Probleme von einer lokalen KI erklären lassen | [Diagnose-KI](Diagnosis-AI.md) |
| Datenschutz | Jede Online-Abfrage einzeln abschalten | [PRIVACY.md](../../../PRIVACY.md) |
| Auf dem Handy öffnen | Adresse und QR-Code für dein Heimnetz | – |

Weiter: [Die Reiter](Tabs.md)
