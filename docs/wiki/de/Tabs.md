# Die Reiter

[← Wiki-Start](Home.md) · [🇬🇧 English](../Tabs.md)

Die Reiter sitzen in der Taskleiste unten. Auf kleinen Bildschirmen zeigen die Reiter nur ihr Symbol. Unten rechts siehst du den Zustand (grün = Mining läuft und alle Karten sind OK, orange = eingeschränkt, rot = keine Verbindung zum Sentinel) und die Uhrzeit. Alle Live-Werte kommen jede Sekunde neu.

## MINING & RIG

Dein Rig auf einen Blick.

- **Netzwerk & Wallet:** Wallet-Guthaben, Treuhand (noch nicht freigegebene Belohnungen – 20 % Service-Bond sind ca. 22 Stunden gesperrt, deshalb kommen Belohnungen verspätet an), DAA-Score, Netzwerk-Difficulty.
- **Live-Netzwerk:** Blöcke pro Minute im ganzen Netzwerk.
- **Hardware & Mining:** heißeste GPU, durchschnittlicher VRAM, Gesamtleistung, Arbeitsspeicher und Effizienz (kH/s pro Watt). Mit Strompreis: Stromkosten und Nettogewinn pro Tag.
- **Miner-Statistik:** Hashrate, Blöcke (Solo) oder Shares und Ablehnungsrate (Pool), KI-Anfragen.
- **Diagramme:** Temperatur/VRAM/RAM, Hashrate und Stromverbrauch über den gewählten Zeitraum.
- **Ertragsschätzung:** KRX und Geld pro Block und pro Tag.
- **Miner Holder Reward:** deine Klammer (5–100 %), Haltequote (Guthaben ÷ Tagesproduktion, 240× = volle Belohnung seit First Contact, vorher 120×), fehlende KRX bis zur nächsten Klammer, die letzten 24 h aufgeteilt in Wallet, Escrow, verbrannt, Topf und Inferenz, und die Klammerleiter. Live von keryx-labs.com; im Pool-Modus für die Mining-Adresse des Pools, wenn du sie in den Einstellungen einträgst.

## ERTRAG & POOLS

- **Ertragsrechner:** was du pro Tag, Woche und Monat erwarten kannst, in KRX und deiner Währung. Er rechnet mit deinem KI-Stufen-Bonus, der Holder-Reward-Stufe, der 20-%-Service-Kaution, die nach etwa 22 h zurückkommt, der Pool-Gebühr und KI-Inferenz-Belohnungen. Deine Live-Werte sind eingetragen; ändere jeden Wert, um durchzuspielen, was wäre wenn („Meine Live-Werte wieder eintragen“ holt sie zurück).
- **Wohin die KRX gehen:** die ganze Subvention deiner Blöcke, aufgeteilt in das, was du behältst, die Kaution, was verbrannt wird, Forschung & Entwicklung und die Pool-Gebühr.
- **Nach First Contact** (nur vor dem Upgrade sichtbar): dein Tier, die Tier-Belohnung und die Holder-Stufe jetzt und ab dem Upgrade, bei gleicher Hashrate und gleich vielen KRX.
- **Warum du mehr oder weniger verdienst als am Tag davor:** vergleicht deinen erwarteten Verdienst der letzten 24 Stunden mit den 24 Stunden davor und teilt den Unterschied in seine Gründe auf: Hashrate des Netzes, KRX-Kurs, deine eigene Hashrate, Holder-Belohnung, Belohnung deiner Stufe, Block-Belohnung und Pool-Gebühr. Feste Rechenregeln, keine KI; Glück bei den Blöcken ist nicht dabei. Der Sentinel zeichnet die Werte selbst alle 10 Minuten auf, solange er läuft. Der erste Vergleich braucht deshalb von zwei Tagen je mindestens 3 Stunden.
- **Was dir mehr bringen würde:** mehr KRX halten, eine andere Stufe, die auf deine Karte passt, oder 10 % weniger Strom, jeweils mit dem Gewinn am Tag, dem Aufwand und dem Risiko. Deine Hashrate mit einem anderen Modell oder weniger Strom kennt vorher niemand, deshalb zeigt der Sentinel, wie viel Hashrate du verlieren darfst, bevor es sich nicht mehr lohnt.
- **Wie voll jede Stufe ist und was sie dir bringt:** der Anteil an allen Blöcken, den T0 bis T8 in der letzten Stunde, in 24 Stunden oder in 7 Tagen gefunden haben (öffentliche Daten von keryx-labs.com), und was jede Stufe bei gleicher Hashrate bringen würde. Ein Hinweis erscheint, wenn eine Stufe über 24 Stunden deutlich mehr Blöcke hat als im Durchschnitt über 7 Tage. Stufen, für die deine Karte zu klein ist, sind abgedunkelt. Unter der Tabelle steht der Topf (Tier-Reserve), der den Bonus der Stufen über 100 % zahlt: wie viele KRX darin sind und ob er den vollen Bonus zahlt. Reicht er nicht, rechnet die Tabelle mit dem kleineren Bonus. Die Kurven zeigen, wie sich der Anteil einer Stufe und der Topf über 24 Stunden, 7 oder 30 Tage entwickeln. Der Sentinel zeichnet sie alle 10 Minuten selbst auf, solange er läuft, deshalb sind sie am Anfang leer.
- **KRX-Pools:** die bekannten Pools mit Gebühr, Auszahlung, Mindestauszahlung und erwarteten KRX pro Tag. „Pools testen“ misst den Ping von deinem PC. Wähle einen Pool, drück „Diesen Pool nutzen“ und lege danach die Start-Datei für den Miner neu an.

- **Erwartet vs. bekommen:** was das Dashboard in den letzten Tagen erwartet hat, neben dem, was wirklich ins Wallet kam, und das Glück in % (100 % = wie erwartet).
- **Holder-Stufe pro Pool:** trag die Mining-Adresse eines Pools ein, dann siehst du seine Live-Stufe in der Pool-Tabelle.

## GPUS

Eine Zeile pro Grafikkarte: Status (🟢 OK, 🟠 warm, 🔴 sehr heiß oder keine Hashrate), Hashrate, Temperatur, Lüfter, Leistung, kH/s pro Watt, VRAM und Last. Darunter Temperatur und Hashrate pro Karte über die Zeit (ein Punkt alle 30 s).

- Die Hashrate pro Karte braucht die **Miner-API**.
- Temperatur, Lüfter, Leistung und VRAM brauchen eine **NVIDIA**-Karte oder eine **AMD**-Karte **unter Linux**. AMD unter Windows zeigt nur die Hashrate.

## FARM

Alle deine Rigs in einer Tabelle: Status, Hashrate, GPUs, akzeptierte und abgelehnte Shares, Miner-Version, letzte Antwort. Dazu Rigs online, Farm-Hashrate, eine Tagesschätzung für die Farm und der Farm-Verlauf. Einrichtung: [Farm](Farm.md).

## KI & INFERENZ

- Dein **Tier** (nach VRAM), das Modell und die Tier-Belohnung.
- **KI-Anfragen (aufgezeichnet):** wie viele Inferenz-Anfragen dein Miner in der letzten Stunde, in 24 Stunden und in 7 Tagen erledigt hat, plus Anfragen pro Stunde als Diagramm. Gespeichert wird nur die Uhrzeit, nie der Inhalt.
- **Jede KI-Anfrage mit Zeitmessung:** jede Anfrage, die dein Miner beantwortet, wird im Miner-Log auf etwa eine Sekunde genau verfolgt: Wartezeit (gesehen → GPU-Start), auf der GPU (das Modell schreibt die Antwort), ins Netzwerk (Antwort angenommen) und gesamt. Karten zeigen den Durchschnitt mit Median, schnellster und langsamster; dazu beantwortet von begonnen, wie lange das Mining in 24 h für KI pausiert hat, verdiente KRX pro Anfrage (Inferenz-Belohnungen ÷ beantwortete Anfragen) und beantwortete Prüf-Challenges. Ein Diagramm und eine Tabelle zeigen die letzten Anfragen. Im Pool-Modus wird auch gemessen (der Pool schickt die Anfrage-ID). Gespeichert werden nur Zeiten, die kurze Anfrage-ID und max_tokens.
- **Inferenzdienst:** beantwortete und bezahlte Anfragen, Status, Fehlschüsse in Folge, Strikes und anstehende Verbrennungen (live von keryx-labs.com).
- **Gut zu wissen:** Proof-of-Model, Aufteilung der Belohnung, Probezeit für neue Adressen, Strikes.
- **KI-Anbieter online:** wie viele Miner gerade welches Tier bedienen.
- **Preise und Kostenrechner:** USD-Preise pro Anfrage aus keryx-node v1.7.0 (vor First Contact: Entwurf aus dem Keryx-Discord). Antwort-Tokens kosten 6-mal so viel wie Prompt-Tokens.

## GATEWAY

Alles zu deinem lokalen [keryx-gateway](https://github.com/Keryx-Labs/keryx-gateway):

- **Status:** online oder nicht, Antwortzeit der Statusabfrage, ob der API-Schlüssel passt, Zahl der Modelle und der günstigste Preis.
- **Modelle und Preise:** live von deinem Gateway (`/v1/models`): jeder Tier mit Modell, Preis pro Anfrage in KRX und deiner Währung und wie viele Miner ihn bedienen. Dein eigener Tier ist markiert.
- **Deine Anfragen über das Gateway:** Anfragen und ausgegebene KRX heute (UTC, wie das Tageslimit des Gateways), der Anteil an deinem Tageslimit als Balken (Limit im selben Reiter eintragen), Antwortzeiten und die letzten 10 Anfragen.
- **Einrichtung** in fünf Schritten.

Der Sentinel liest nur `/healthz` und `/v1/models`, das kostet nichts. Bezahlte Anfragen gehen nur aus KERYX-KI FRAGEN raus.

## KERYX-KI FRAGEN

Stell der Keryx-KI direkt aus dem Sentinel Fragen. Jede Antwort ist eine bezahlte Anfrage im Keryx-Netzwerk, signiert mit einem Wallet-Schlüssel. Der Sentinel fasst keine Schlüssel an und spricht deshalb mit dem offiziellen [keryx-gateway](https://github.com/Keryx-Labs/keryx-gateway), das seine eigene Wallet auf deinem PC hält:

1. Lade keryx-gateway von seiner [Release-Seite](https://github.com/Keryx-Labs/keryx-gateway/releases) herunter.
2. Leg mit `keryx-agent init` die Wallet an, schick etwas KRX an die angezeigte Adresse, wähle einen API-Schlüssel (`KERYX_GATEWAY_API_KEY`) und starte `keryx-gateway`.
3. Trag im Reiter **GATEWAY** die URL `http://127.0.0.1:8788` und deinen API-Schlüssel ein. Anfrage-Format (**OpenAI-kompatibel**) und Modell (**auto**) stimmen schon; du findest sie unter EINSTELLUNGEN & INFO → **KI-Anfragen & Diagnose**.

Wähle ein Tier mit Chat-Modell (seit First Contact T2 und T4–T8, vorher T2–T7) und frag los. Unter jeder Antwort siehst du die echten Kosten in KRX, die Anfrage-Transaktion und den Block. Quellen aus der Websuche des Gateways werden ebenfalls angezeigt. Stellst du dieselbe Frage innerhalb von 10 Minuten nochmal, kommt die gespeicherte Antwort, ohne doppelt zu bezahlen. Ausgabegrenzen stellst du im Gateway ein (`KERYX_GATEWAY_MAX_COST_SOMPI`, `KERYX_GATEWAY_DAILY_LIMIT_SOMPI`).

## EINSTELLUNGEN & INFO

- **Einstellungen:** Wallet, Miner und Node, Start-Datei für den Miner, Farm, Alarme, KI, Datenschutz und die Adresse fürs Handy. Jede Änderung wird sofort gespeichert.
- **Diagnose:** eine regelbasierte Prüfung, die immer läuft (Miner/Node aus, Hitze, Hashrate-Einbruch, wenige Peers, verwaiste Blöcke, Ablehnungsrate, alte Miner-Version, Trends …). Optional stellst du der [Diagnose-KI](Diagnosis-AI.md) eine Frage.
- **Prognose & Meilenstein**, **Netzwerk-Details**, **Wallet-Verlauf** (echte, gemessene Änderung), **Trends & Hochrechnung**, **Node**-Details aus dem Node-Log.
- **Datenquellen:** woher jeder Wert kommt und ob es funktioniert.
- **Hilfe & Support:** der Knopf **🐞 Problem auf GitHub melden**.
