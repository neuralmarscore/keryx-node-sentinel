# Diagnose-KI (optional)

[← Wiki-Start](Home.md) · [🇬🇧 English](../Diagnosis-AI.md)

Die regelbasierte Diagnose unter **EINSTELLUNGEN & INFO** läuft immer und braucht keine KI. Optional erklärt ein Sprachmodell die Befunde in einfachen Worten und beantwortet Fragen wie „Warum ist meine Hashrate niedriger als gestern?“ oder „War die letzte Nacht stabil?“. Es antwortet in der Sprache, die du gewählt hast.

## Einrichten (ein Klick)

Einmal aus dem Programmordner starten:

- Windows: `setup-ai.bat`
- Linux: `bash setup-ai.sh`

Das installiert [Ollama](https://ollama.com) und ein Modell. Danach wird der Knopf **🩺 Mit KI erklären** aktiv.

Oder installiere Ollama selbst und lade ein Modell, zum Beispiel `ollama pull qwen3:8b`. Modelle mit 7–14 Milliarden Parametern liefern brauchbare Antworten.

## Einstellungen

**EINSTELLUNGEN & INFO** → **KI-Anfragen & Diagnose**:

- **Endpunkt:** Standard ist `http://localhost:11434` (lokales Ollama). Jeder OpenAI-kompatible Endpunkt geht.
- **Modell:** der Name eines Modells, das du geladen hast.
- **API-Schlüssel:** nur für Cloud-Dienste; wird nie gespeichert.

## Datenschutz

Gesendet werden nur anonymisierte Fakten: Hashrate, Temperaturen, Peers, Trends, eine 24-Stunden-Zusammenfassung. Keine Wallet-Adresse, keine IP, kein Benutzername. Mit einem lokalen Modell verlässt nichts deinen PC. Bei einem Cloud-Endpunkt gehen die Fakten an diesen Anbieter.

## Tipp

Ein Modell auf der Mining-GPU konkurriert mit dem Miner. Sinkt deine Hashrate, während die KI antwortet, lass das Modell auf der CPU oder auf einem anderen PC laufen (dessen Adresse als Endpunkt eintragen).
