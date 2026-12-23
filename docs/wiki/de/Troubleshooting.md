# Probleme & FAQ

[← Wiki-Start](Home.md) · [🇬🇧 English](../Troubleshooting.md)

Die Liste **Datenquellen** ganz unten unter **EINSTELLUNGEN & INFO** zeigt für jeden Wert, woher er kommt und ob es funktioniert. Schau zuerst dort nach.

## „Miner-Log nicht gefunden“ / Hashrate zeigt –

Der Sentinel findet `keryx-miner.log` und das `keryx.log` der Node selbst, solange Miner und Node auf demselben PC laufen, auch nach einem Update in einen neuen Ordner. Klappt das nicht, setz die Umgebungsvariable `KERYX_MINER_LOG` auf den vollen Pfad. Einfacher: Starte den Miner mit `--api-bind 127.0.0.1:4067` – dann kommt die Hashrate aus der Miner-API.

## Hashrate zeigt direkt nach dem Miner-Start 0

Normal. Nach dem Start lädt der Miner zuerst sein KI-Modell herunter (Minuten bis Stunden, von wenigen GB bis über 100 GB beim höchsten Tier) und zeigt währenddessen 0 hash/s.

## „Node per wRPC nicht erreichbar“

Die Node muss mit wRPC auf Port 24110 laufen (`ws://127.0.0.1:24110`). Für das Guthaben aus der Node braucht sie außerdem den UTXO-Index. Prüfen kannst du das mit `wrpc_test.py` (Python-Version).

- **Node auf einem anderen PC:** Unter **EINSTELLUNGEN & INFO** → **Miner & Node** dessen Adresse eintragen (z. B. `ws://192.168.1.20:24110`) und diese Node mit `--rpclisten-json=0.0.0.0:24110` starten. Nur im Heimnetz – den Port nie im Router freigeben.
- **Kein eigener Node** (z. B. Pool-Mining): Unter „Node“ den Haken bei „Ich betreibe keinen eigenen Node“ setzen. Die Warnung verschwindet, Netzwerkdaten kommen dann von keryx-labs.com.

## GPU-Werte zeigen „k. A.“ oder „n/a“

- NVIDIA: NVIDIA-Treiber installieren oder aktualisieren. Der offizielle keryx-miner braucht Treiber 595 oder neuer.
- AMD unter Linux: braucht den normalen `amdgpu`-Treiber; die Werte kommen aus `/sys/class/drm`.
- AMD unter Windows: Sensoren werden nicht unterstützt (keine einfache offene Schnittstelle). Die Hashrate pro Karte kommt trotzdem über die Miner-API.

## Ein Rig in der Farm zeigt „Antwortet nicht“

- Läuft sein Miner mit `--api-bind 0.0.0.0:4067`?
- Öffnet sich `http://RIG-IP:4067/mmpos` im Browser auf dem Sentinel-PC?
- Windows-Firewall auf dem Rig: Port 4067 fürs private Netzwerk erlauben.
- Hat das Rig eine neue IP-Adresse bekommen? Gib ihm im Router eine feste.

## Wallet-Guthaben zeigt 0

Prüfe die Adresse (beginnt mit `keryx:`). Hast du „Wallet-Guthaben über keryx-labs.com“ abgeschaltet, kommt das Guthaben von deiner Node – dann braucht die Node den UTXO-Index.

## Belohnungen kommen spät / Wallet-Verlauf sieht falsch aus

20 % jeder Blockbelohnung sind ein Service-Bond, der ca. 22 Stunden gesperrt ist. Neue Auszahlungsadressen starten außerdem mit ca. 14 Stunden Probezeit zum Tier-0-Satz. Kurze Zeiträume können deshalb schief aussehen; schau auf 7 Tage.

## Windows meldet „Der Computer wurde durch Windows geschützt“

Das Programm ist noch nicht code-signiert. Siehe [Installation](Installation.md#windows-warnung-der-computer-wurde-durch-windows-geschützt).

## Das Bild wird kurz dunkler

Seit v0.20 behoben. Aktualisiere auf die neueste Version.

## Eine Fehlermeldung statt des Dashboards

Klick direkt darunter auf **🐞 Problem auf GitHub melden**. Fehler und Systemdaten werden anonymisiert für dich eingetragen. Du siehst alles, bevor du es abschickst.

## Wo sind meine Daten?

`sentinel_state.json` (Einstellungen) und `keryx_data.db` (Verlauf) neben dem Programm. Gib sie nicht weiter. Für den Support nimm das anonymisierte ZIP: **EINSTELLUNGEN & INFO** → **Support-Export**.

## Immer noch Probleme?

[Meldung auf GitHub öffnen](https://github.com/neuralmarscore/keryx-node-sentinel/issues) oder schreib **raran88** auf Discord.
