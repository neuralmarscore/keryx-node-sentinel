# Installation

[← Wiki-Start](Home.md) · [🇬🇧 English](../Installation.md)

## Weg 1: fertiges Programm (empfohlen)

Kein Python nötig.

1. Öffne die [Release-Seite](https://github.com/neuralmarscore/keryx-node-sentinel/releases) und lade
   - `KeryxNodeSentinel-windows.zip` für Windows oder
   - `KeryxNodeSentinel-linux.zip` für Linux herunter.
2. Entpacke das ZIP in einen eigenen Ordner, zum Beispiel `C:\KeryxSentinel` oder `~/keryx-sentinel`.
3. Starte `KeryxNodeSentinel.exe` (Windows) oder `KeryxNodeSentinel` (Linux).

Du bist nicht sicher, woher dein ZIP stammt? [Ist mein Sentinel echt?](Genuine.md)

Das Dashboard öffnet sich in einem eigenen Fenster. **Lass das kleine Startfenster offen** – wenn du es schließt, stoppen der Sentinel, die Aufzeichnung und die Alarme.

Deine Einstellungen (`sentinel_state.json`) und der Verlauf (`keryx_data.db`) liegen neben dem Programm. Behalte den Ordner bei Updates und gib diese beiden Dateien nicht weiter.

### Windows-Warnung „Der Computer wurde durch Windows geschützt“

Das Programm ist noch nicht code-signiert, deshalb kann Windows SmartScreen oder dein Virenscanner warnen. Wenn du es von der offiziellen Release-Seite hast, klick auf **Weitere Informationen → Trotzdem ausführen**. Wenn dir das lieber ist, nimm Weg 2: Dort kannst du jede Zeile des Codes lesen. Siehe auch die [Code-Signing-Richtlinie](../../../CODE_SIGNING_POLICY.md).

## Weg 2: Python-Version

Braucht Python 3.10 oder neuer.

- **Windows:** Doppelklick auf `install.bat`. Es fragt nach einem Ordner, installiert bei Bedarf Python, richtet alles ein und legt eine Verknüpfung auf den Desktop.
- **Linux:** einmal `bash install.sh` ausführen. Es legt einen Eintrag im Anwendungsmenü an.
- **Ohne Installer:** `start.bat` (Windows) oder `bash start.sh` (Linux) legt eine eigene Python-Umgebung an und startet das Dashboard.

Von Hand:

```
pip install -r requirements.txt
python run_sentinel.py
```

## Aktualisieren

Gibt es eine neue Version, zeigt das Dashboard oben **UPDATE VERFÜGBAR**. Im fertigen Programm klickst du auf **Jetzt aktualisieren**. Oder von Hand: Lade das neue ZIP herunter und entpacke es **in denselben Ordner** (alte Dateien überschreiben). Einstellungen und Verlauf bleiben erhalten.

## Deinstallieren

Der Sentinel macht keine Einträge in der Windows-Registry und installiert keinen Dienst.

1. Schließ das kleine Startfenster, damit der Sentinel stoppt.
2. Möchtest du Einstellungen und Verlauf behalten? Dann kopiere vorher `sentinel_state.json` und `keryx_data.db` an einen anderen Ort.
3. Lösch den Ordner des Sentinel. Damit sind auch Einstellungen, Verlauf, Schlüssel und Zertifikate weg.
4. Nur mit dem Installer (Weg 2): Lösch die Verknüpfung „Keryx Node Sentinel“ auf dem Desktop (Windows) oder `~/.local/share/applications/keryx-node-sentinel.desktop` (Linux).

Python und Ollama sind eigene Programme, falls der Installer oder `setup-ai` sie für dich eingerichtet hat. Entferne sie wie gewohnt (Windows: Einstellungen → Apps), wenn nichts anderes sie braucht.

## Was der Sentinel braucht

| Für | Du brauchst |
|---|---|
| Hashrate, Blöcke, KI-Anfragen | Das Miner-Log `keryx-miner.log` (wird an den üblichen Orten automatisch gefunden) oder die Miner-API |
| Node-Status, DAA-Score, Guthaben | Die Keryx-Node mit wRPC auf `ws://127.0.0.1:24110` (Guthaben: Node mit UTXO-Index gestartet) |
| GPU-Temperatur, Leistung, VRAM | NVIDIA-Karte mit Treiber oder AMD-Karte unter Linux |
| Kurs, Netzwerkdaten, Update-Prüfung | Internet (jede Abfrage lässt sich abschalten, siehe [PRIVACY.md](../../../PRIVACY.md)) |

Weiter: [Erster Start](First-start.md)
