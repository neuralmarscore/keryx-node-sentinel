# Is my Sentinel genuine?

[← Wiki home](Home.md) · [🇩🇪 Deutsch](de/Genuine.md)

Anyone may copy the code, so a fake can look exactly like the real program. What a fake cannot copy is the address, the signature and the proof of origin.

**Check before you start the program.** A fake can show you anything once it runs.

## 1. The address (10 seconds)

The only official downloads are at

`https://github.com/neuralmarscore/keryx-node-sentinel/releases`

Did you get the ZIP from a chat, a mail, a video description or another GitHub account? Delete it and download it there.

## 2. The checksum (1 minute)

Open the release of your version on that page and open its file `SHA256SUMS`. Then calculate the checksum of your ZIP:

**Windows** (PowerShell, in the folder with the ZIP)

```powershell
(Get-FileHash .\KeryxNodeSentinel-windows.zip -Algorithm SHA256).Hash.ToLower()
```

**Linux**

```bash
sha256sum KeryxNodeSentinel-linux.zip
```

It must be exactly the value in `SHA256SUMS`. If one character differs, do not start the program. Check first that you opened the release of the same version.

## 3. The proof of origin (from version 0.37.0)

GitHub records for every ZIP that it was built from this source code by this project's build. Nobody can make that record for a file from another project. You need the free [GitHub CLI](https://cli.github.com) and a GitHub account (run `gh auth login` once):

```
gh attestation verify KeryxNodeSentinel-windows.zip --repo neuralmarscore/keryx-node-sentinel --signer-workflow neuralmarscore/keryx-node-sentinel/.github/workflows/build.yml
```

`Verification succeeded!` means the file is genuine. On Linux use `KeryxNodeSentinel-linux.zip`.

## 4. The signature (for experts)

`SHA256SUMS` is signed on the developer's own computer with a key that is not on GitHub. So this check holds even if somebody took over the GitHub account. Save this public key as `release-signing.pub`:

```
-----BEGIN PUBLIC KEY-----
MCowBQYDK2VwAyEA3IqaTZOUtVC+nwmFiFR3tLJhyikhoytiwKxeegiFIv0=
-----END PUBLIC KEY-----
```

Download `SHA256SUMS` and `SHA256SUMS.sig` from the release, then (OpenSSL 3):

```bash
openssl pkeyutl -verify -pubin -inkey release-signing.pub -rawin -in SHA256SUMS -sigfile SHA256SUMS.sig
```

`Signature Verified Successfully` is the right answer. Then compare the checksum as in step 2.

"Update now" in the dashboard does this check by itself and refuses everything that is not signed. If you started with a genuine Sentinel, its updates are genuine too.

## Signs of a fake

- It asks for your **private key or seed phrase**. The Sentinel never does.
- It asks for money, a licence key or an account.
- It wants you to switch off your virus scanner.
- It comes from another address than the one above.

## I started a fake. What now?

1. Disconnect the PC from the internet and close the program.
2. From **another, clean device**, move your KRX to a new wallet with a new seed phrase, if the old wallet or its seed phrase was ever on that PC.
3. Change your passwords from the clean device and run a full virus scan, or better, reinstall the PC.
4. Please report the address of the fake: [open an issue](https://github.com/neuralmarscore/keryx-node-sentinel/issues) or write to `raran88` on Discord.
