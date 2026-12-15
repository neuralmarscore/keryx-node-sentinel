# Die Reiter

[← Wiki-Start](Home.md) · [🇬🇧 English](../Tabs.md)

Die Reiter sitzen in der Taskleiste unten. In kleinen Fenstern wird bei den nicht gewählten Reitern nur das Symbol gezeigt. Unten rechts siehst du, ob Node oder Live-Stream verbunden sind (grün = System aktiv, orange = eingeschränkt), und die Uhrzeit.

## MINING & RIG

Dein Rig auf einen Blick.

- **Netzwerk & Wallet:** Wallet-Guthaben, Treuhand (noch nicht freigegebene Belohnungen – 20 % Service-Bond sind ca. 22 Stunden gesperrt, deshalb kommen Belohnungen verspätet an), DAA-Score, Netzwerk-Difficulty.
- **Live-Netzwerk:** Blöcke pro Minute im ganzen Netzwerk.
- **Hardware & Mining:** heißeste GPU, durchschnittlicher VRAM, Gesamtleistung, Arbeitsspeicher und Effizienz (kH/s pro Watt). Mit Strompreis: Stromkosten und Nettogewinn pro Tag.
- **Miner-Statistik:** Hashrate, Blöcke (Solo) oder Shares und Ablehnungsrate (Pool), KI-Anfragen.
- **Diagramme:** Temperatur/VRAM/RAM, Hashrate und Stromverbrauch über den gewählten Zeitraum.
- **Ertragsschätzung:** KRX und Geld pro Block und pro Tag.

## GPUS

Eine Zeile pro Grafikkarte: Status (🟢 OK, 🟠 warm, 🔴 sehr heiß oder keine Hashrate), Hashrate, Temperatur, Lüfter, Leistung, kH/s pro Watt, VRAM und Last. Darunter Temperatur und Hashrate pro Karte über die Zeit (ein Punkt alle 30 s).

- Die Hashrate pro Karte braucht die **Miner-API**.
- Temperatur, Lüfter, Leistung und VRAM brauchen eine **NVIDIA**-Karte oder eine **AMD**-Karte **unter Linux**. AMD unter Windows zeigt nur die Hashrate.

## FARM

Alle deine Rigs in einer Tabelle: Status, Hashrate, GPUs, akzeptierte und abgelehnte Shares, Miner-Version, letzte Antwort. Dazu Rigs online, Farm-Hashrate, eine Tagesschätzung für die Farm und der Farm-Verlauf. Einrichtung: [Farm](Farm.md).

## KI & INFERENZ

- Dein **Tier** (nach VRAM), das Modell und die Tier-Belohnung.
- **KI-Anfragen (aufgezeichnet):** wie viele Inferenz-Anfragen dein Miner in der letzten Stunde, in 24 Stunden und in 7 Tagen erledigt hat, plus Anfragen pro Stunde als Diagramm. Gespeichert wird nur die Uhrzeit, nie der Inhalt.
- **Gut zu wissen:** Proof-of-Model, Aufteilung der Belohnung, Probezeit für neue Adressen, Strikes.
- **KI-Anbieter online:** wie viele Miner gerade welches Tier bedienen.
- **Preisentwurf und Kostenrechner** (Entwurf aus dem Keryx-Discord, kein offizieller Tarif).

## KERYX-KI FRAGEN

Eine echte Keryx-KI-Anfrage heißt, eine Transaktion mit deinem Wallet-Schlüssel zu signieren. Der Sentinel fasst private Schlüssel nie an, deshalb erklärt dieser Reiter die Möglichkeiten und kann mit einem Gateway reden, das du selbst betreibst (zum Beispiel ein lokales keryx-gateway). Für echte Anfragen nimm den offiziellen [keryx-agent](https://github.com/Keryx-Labs/keryx-gateway).

## EINSTELLUNGEN & INFO

- **Diagnose:** eine regelbasierte Prüfung, die immer läuft (Miner/Node aus, Hitze, Hashrate-Einbruch, wenige Peers, verwaiste Blöcke, Ablehnungsrate, alte Miner-Version, Trends …). Optional stellst du der [Diagnose-KI](Diagnosis-AI.md) eine Frage.
- **Prognose & Meilenstein**, **Netzwerk-Details**, **Wallet-Verlauf** (echte, gemessene Änderung), **Trends & Hochrechnung**, **Node**-Details aus dem Node-Log.
- **Datenquellen:** woher jeder Wert kommt und ob es funktioniert.
- **Hilfe & Support:** der Knopf **🐞 Problem auf GitHub melden**.
