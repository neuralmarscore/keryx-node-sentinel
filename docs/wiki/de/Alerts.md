# Discord-Alarme

[← Wiki-Start](Home.md) · [🇬🇧 English](../Alerts.md)

Der Sentinel kann eine Nachricht in einen Discord- (oder Slack-)Kanal schicken, wenn etwas schiefläuft – auch ohne offenen Browser. Der Sentinel selbst muss laufen.

## Discord-Webhook anlegen

1. Öffne in Discord deinen eigenen Server (oder leg einen nur für dich an).
2. Kanaleinstellungen (Zahnrad) → **Integrationen** → **Webhooks** → **Neuer Webhook**.
3. Klick auf **Webhook-URL kopieren**.

Behandle diese URL wie ein Passwort: Wer sie hat, kann in diesen Kanal schreiben.

## Im Sentinel eintragen

Startmenü → **🔔 Erweitert: Webhook-Alarme** → URL einfügen → **Testnachricht senden**. In Discord sollte „Testnachricht – Alarme funktionieren.“ erscheinen.

## Wofür du eine Nachricht bekommst

| Problem | Wann |
|---|---|
| Miner läuft nicht | Kein Miner-Prozess und das Log hat sich 5 Minuten nicht geändert |
| Node läuft nicht | Keine wRPC-Antwort, kein Node-Prozess, altes Log |
| GPU sehr heiß | Ab 85 °C. Bei mehreren Karten nennt die Nachricht die Karte |
| Eine Karte liefert keine Hashrate | Bei mehreren Karten: eine Karte auf 0 MH/s, während die anderen laufen |
| Hashrate eingebrochen | Letzte 10 Minuten niedriger als die 24 Stunden davor (Schwelle einstellbar, braucht 3 h Verlauf) |
| Rig antwortet nicht / 0 MH/s | Für Rigs in der [Farm](Farm.md) |

Ein Problem muss zweimal hintereinander auftreten (ca. eine Minute), bevor es gemeldet wird – so spammen kurze Aussetzer nicht. Solange es anhält, kommt die Nachricht einmal pro Stunde. Ist es behoben, bekommst du eine ✅ „Problem behoben“-Nachricht.

Die Nachrichten kommen in der Sprache, die du im Startmenü gewählt hast.
