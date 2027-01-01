# Alarme: Handy, E-Mail, Discord

[← Wiki-Start](Home.md) · [🇬🇧 English](../Alerts.md)

Der Sentinel sagt dir Bescheid, wenn etwas schiefläuft – auch ohne offenen Browser. Der Sentinel selbst muss laufen. Nutze einen Weg oder mehrere: **EINSTELLUNGEN & INFO** → **Alarme: Handy, E-Mail, Discord** → **Testnachricht senden**.

## Push aufs Handy (ntfy)

[ntfy](https://ntfy.sh) ist ein kostenloser Open-Source-Push-Dienst mit App für Android (Google Play, F-Droid) und iPhone.

1. **Push-Nachrichten senden** ankreuzen. Der Sentinel erstellt ein langes zufälliges Thema, z. B. `keryx-1HXiiYtxxAbIVOlQmdo6Dsz1`.
2. Android: Den QR-Code unter dem Thema mit der Handykamera scannen – die ntfy-App öffnet sich und abonniert. Oder in der App auf **+** tippen, Thema eingeben, **Abonnieren**.
3. **Testnachricht senden** drücken.

Das Thema ist wie ein Passwort: Wer es kennt, kann deine Alarme lesen. **Neues Thema** erstellt ein frisches. Du kannst auch einen eigenen ntfy-Server betreiben und seine Adresse eintragen (plus Zugangs-Token, wenn er geschützt ist).

## E-Mail

**E-Mails senden** ankreuzen und SMTP-Server, Port, Login, Passwort und Empfänger deines Mail-Anbieters eintragen. Gmail: `smtp.gmail.com`, Port `587` und ein [App-Passwort](https://myaccount.google.com/apppasswords) statt deines normalen Passworts. Port 465 nutzt TLS von Anfang an, jeder andere Port STARTTLS; das Passwort wird nie unverschlüsselt gesendet. Es wird nur auf diesem PC in `notify_secrets.json` gespeichert.

## Discord-/Slack-Webhook

1. Öffne in Discord deinen eigenen Server (oder leg einen nur für dich an).
2. Kanaleinstellungen (Zahnrad) → **Integrationen** → **Webhooks** → **Neuer Webhook**.
3. Klick auf **Webhook-URL kopieren** und füge sie bei **Webhook-URL** ein.

Behandle diese URL wie ein Passwort: Wer sie hat, kann in diesen Kanal schreiben.

## Wofür du eine Nachricht bekommst

| Problem | Wann |
|---|---|
| Miner läuft nicht | Kein Miner-Prozess und das Log hat sich 5 Minuten nicht geändert |
| Node läuft nicht | Keine wRPC-Antwort, kein Node-Prozess, altes Log |
| GPU sehr heiß | Ab 85 °C. Bei mehreren Karten nennt die Nachricht die Karte |
| Eine Karte liefert keine Hashrate | Bei mehreren Karten: eine Karte auf 0 MH/s, während die anderen laufen |
| Hashrate eingebrochen | Letzte 10 Minuten niedriger als die 24 Stunden davor (Schwelle einstellbar, braucht 3 h Verlauf) |
| Neues zu deiner Stufe | Deine Stufe hat über 24 Stunden deutlich mehr Blöcke als im Durchschnitt über 7 Tage, oder der Topf zahlt deinen Bonus nicht mehr ganz (nur Stufen über 100 %) und wenn er es wieder tut. Kommt einmal, nicht jede Stunde; abschaltbar |
| Rig antwortet nicht / 0 MH/s | Für Rigs in der [Farm](Farm.md) |
| Watchdog-Schritt | Ein [Mining-OS-Rig](Farm.md#5-farm-steuerung-keryx-mining-os-rigs) hat seinen hängenden Miner neu gestartet, nach 3 Neustarts in einer Stunde aufgegeben oder sich neu gestartet, weil der Treiber eine GPU verloren hat (einmal pro Schritt) |

Ein Problem muss zweimal hintereinander auftreten (ca. eine Minute), bevor es gemeldet wird – so spammen kurze Aussetzer nicht. Solange es anhält, kommt die Nachricht einmal pro Stunde. Ist es behoben, bekommst du eine ✅ „Problem behoben“-Nachricht.

Die Nachrichten kommen in der Sprache, die du im Dashboard gewählt hast.
