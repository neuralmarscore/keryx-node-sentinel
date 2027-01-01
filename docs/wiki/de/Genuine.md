# Ist mein Sentinel echt?

[← Wiki-Start](Home.md) · [🇬🇧 English](../Genuine.md)

Den Code darf jeder kopieren, deshalb kann eine Fälschung genauso aussehen wie das echte Programm. Nicht kopieren lassen sich die Adresse, die Signatur und der Herkunftsnachweis.

**Prüfe, bevor du das Programm startest.** Läuft eine Fälschung erst einmal, kann sie dir alles Mögliche anzeigen.

## 1. Die Adresse (10 Sekunden)

Die einzigen offiziellen Downloads liegen unter

`https://github.com/neuralmarscore/keryx-node-sentinel/releases`

Hast du das ZIP aus einem Chat, einer Mail, einer Videobeschreibung oder von einem anderen GitHub-Konto? Dann lösch es und lade es dort neu herunter.

## 2. Die Prüfsumme (1 Minute)

Öffne auf dieser Seite das Release deiner Version und darin die Datei `SHA256SUMS`. Berechne dann die Prüfsumme deines ZIPs:

**Windows** (PowerShell, im Ordner mit dem ZIP)

```powershell
(Get-FileHash .\KeryxNodeSentinel-windows.zip -Algorithm SHA256).Hash.ToLower()
```

**Linux**

```bash
sha256sum KeryxNodeSentinel-linux.zip
```

Es muss genau der Wert aus `SHA256SUMS` herauskommen. Weicht auch nur ein Zeichen ab, starte das Programm nicht. Schau vorher nach, ob du das Release derselben Version geöffnet hast.

## 3. Der Herkunftsnachweis (ab Version 0.37.0)

GitHub hält zu jedem ZIP fest, dass es beim Bauen dieses Projekts aus diesem Quellcode entstanden ist. Für eine Datei aus einem anderen Projekt kann niemand diesen Nachweis erzeugen. Du brauchst das kostenlose [GitHub CLI](https://cli.github.com) und ein GitHub-Konto (einmal `gh auth login` ausführen):

```
gh attestation verify KeryxNodeSentinel-windows.zip --repo neuralmarscore/keryx-node-sentinel --signer-workflow neuralmarscore/keryx-node-sentinel/.github/workflows/build.yml
```

`Verification succeeded!` heißt: Die Datei ist echt. Unter Linux nimmst du `KeryxNodeSentinel-linux.zip`.

## 4. Die Signatur (für Fortgeschrittene)

`SHA256SUMS` wird auf dem Computer des Entwicklers signiert, mit einem Schlüssel, der nicht auf GitHub liegt. Diese Prüfung hält also auch dann, wenn jemand das GitHub-Konto übernommen hat. Speichere diesen öffentlichen Schlüssel als `release-signing.pub`:

```
-----BEGIN PUBLIC KEY-----
MCowBQYDK2VwAyEA3IqaTZOUtVC+nwmFiFR3tLJhyikhoytiwKxeegiFIv0=
-----END PUBLIC KEY-----
```

Lade `SHA256SUMS` und `SHA256SUMS.sig` aus dem Release herunter, dann (OpenSSL 3):

```bash
openssl pkeyutl -verify -pubin -inkey release-signing.pub -rawin -in SHA256SUMS -sigfile SHA256SUMS.sig
```

Richtig ist die Antwort `Signature Verified Successfully`. Vergleiche danach die Prüfsumme wie in Schritt 2.

„Jetzt aktualisieren“ im Dashboard macht diese Prüfung von selbst und lehnt alles ab, was nicht signiert ist. Wer mit einem echten Sentinel angefangen hat, bekommt also auch echte Updates.

## Daran erkennst du eine Fälschung

- Sie fragt nach deinem **privaten Schlüssel oder deiner Seed-Phrase**. Der Sentinel tut das nie.
- Sie will Geld, einen Lizenzschlüssel oder ein Konto.
- Du sollst deinen Virenscanner ausschalten.
- Sie kommt von einer anderen Adresse als der oben.

## Ich habe eine Fälschung gestartet. Was nun?

1. Trenne den PC vom Internet und schließ das Programm.
2. Lag die Wallet oder ihre Seed-Phrase jemals auf diesem PC, dann schick deine KRX von einem **anderen, sauberen Gerät** aus auf eine neue Wallet mit neuer Seed-Phrase.
3. Ändere deine Passwörter am sauberen Gerät und lass einen vollständigen Virenscan laufen, oder besser: Setz den PC neu auf.
4. Melde bitte die Adresse der Fälschung: [Issue öffnen](https://github.com/neuralmarscore/keryx-node-sentinel/issues) oder `raran88` auf Discord schreiben.
