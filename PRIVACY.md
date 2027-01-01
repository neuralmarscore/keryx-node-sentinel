# Privacy policy – Keryx Node Sentinel

Keryx Node Sentinel runs entirely on your own computer. It has no account, no analytics and no telemetry, and it never handles private keys. This page lists every connection the program makes and every file it stores.

## What stays on your computer

| What | Where | Contents |
| --- | --- | --- |
| Settings | `sentinel_state.json` next to the program | Your settings, including the wallet address you enter (plain text) |
| History | `keryx_data.db` next to the program | GPU, hashrate and network samples, the block share of each tier and the state of the tier reserve, and what your earnings depend on (your hashrate, network hashrate, KRX price, block subsidy, pool fee, tier and holder reward; both every 10 minutes, kept for 90 days), wallet balance history (wallet stored only as a hash), the times of each AI request your miner answers (arrival, GPU start and end, delivery; short request ID and max_tokens, never its content) and of each request you send through the keryx-gateway (tier, answer time, cost, never the question or answer) |
| Log files it reads | your miner and node folders | Read only, never changed or uploaded |

| Farm control | `control_key.json`, `control_rigs.json`, `control_auth.json`, `oc_profiles.json` next to the program | This PC's signing key (keep it private), the paired rigs with their certificate fingerprints, the control password as a salted hash (PBKDF2-SHA512), your overclock profiles |
| HTTPS | `https/cert.pem`, `https/key.pem` next to the program | The certificate this PC shows to phones and other devices |
| Wallet guard | `wallet_watch.json` next to the program | Highest balance seen, transfers that left your wallet with their receivers, your answers, and for a report you sent: its random number, the key for the answer and the answer. Entries are deleted after 30 days |
| Coin check | `coin_checks.json` next to the program | Your last ten questions: name of the project, time, random number, the key and the name of the place for the answer, and the answer |
| Alert channels | `notify_secrets.json` next to the program | ntfy topic and token, e-mail server login and password |
| Guardian Watch, helping | `watch_helper.key` next to the program | Only if you switched on "Help with my node": the random key that signs the reports |

Delete these files to remove all stored data.

## Connections the Sentinel makes on its own

You can switch each of these off in the SETTINGS & INFO tab under **Privacy: online lookups**. Starting the program with the environment variable `KERYX_OFFLINE=1` switches all of them off.

| Lookup | Server | What is sent | Default |
| --- | --- | --- | --- |
| KRX price and exchange rate | api.coinpaprika.com, api.nonkyc.io, api.frankfurter.dev | Nothing personal; a normal web request | on |
| Keryx network data | keryx-labs.com (live block stream, AI provider list, block share per tier, state of the tier reserve) | Nothing personal; your own blocks are recognized locally | on |
| Wallet balance, holder reward, inference service standing | keryx-labs.com | **Your wallet address** | on |
| Wallet guard: transfers that left your wallet | keryx-labs.com | **Your wallet address** and other addresses you enter for the guard; same switch as the wallet balance | on |
| Update check | api.github.com | Nothing personal; asks for the newest releases of node, miner and Sentinel | on |
| Guardian Watch | ntfy.sh (public notice board) | Nothing personal; fetches the signed message of the Chain Review Guardian about the state of the Keryx network once a minute | on |

Like any web request, each of these servers sees your IP address. Their own privacy policies apply.

## Connections only when you set them up

These are off until you enter an address for them:

- **Help with my node** (Guardian Watch): off until you switch it on. Then every 10 minutes, and at once when many blocks are taken back, a short report goes to the public notice board ntfy.sh: the time, the DAA score and the number of chain blocks taken back, as your own node sees them. No wallet address, no name. The report is signed with a random key that is made only for this, so that the Chain Review Guardian of raran88 counts every helper once. With this key anyone can see that reports come from the same helper, but not who that is. Everybody can read the reports, ntfy.sh keeps them for about 12 hours and sees your IP address. The settings show exactly what is sent. The key is in `watch_helper.key` next to the program; if you delete it, a new one is made.
- **Local node and miner** (`127.0.0.1`): JSON wRPC of your node, the miner API. They never leave your computer.
- **Pool ping** (Earnings & pools tab): only when you press "Test pools". It opens a plain connection to each pool server in the list (or its website), measures the time and closes it. Nothing is sent, no wallet address.
- **Pool API**: the URL you enter, with your wallet address if your URL contains `{address}`.
- **Webhook alerts** (Discord, Slack): short status messages such as "miner stopped" or "GPU 87 °C".
- **Diagnosis AI**: anonymized facts (hashrate, temperatures, peers, trends; no wallet address, no IP, no user name) go to the endpoint you choose. With a local model such as Ollama nothing leaves your computer.
- **Ask Keryx AI**: your question goes to the gateway you enter.
- **Farm rigs**: the miner API of each rig you enter (usually in your home network) is asked for its hashrate every 15 s. Nothing is sent to the rigs.
- **Farm control** (Keryx Mining OS rigs you pair): status requests every 15 s and the commands you give, end-to-end encrypted and signed, straight to the rig in your home network. No server in between.
- **Push alerts** (ntfy): the alert texts go to the ntfy server you use (ntfy.sh by default, or your own) under your secret topic. Anyone who knows the topic can read them.
- **E-mail alerts**: the alert texts go through the SMTP server you enter, logged in with your account, encrypted (TLS).

## Report a theft to the Chain Review Guardian

If KRX leave your wallet, the Sentinel asks whether it was you. **Nothing is sent unless you press "That was not me" and then "Send the report".** Please use it only in an emergency.

- **What is sent:** your wallet address, the transfers that left it (amount, receiver, transaction number), the time, a random number, and a random key and address for the answer. Never your name, your PC's name, secret words or private keys.
- **To whom:** the Chain Review Guardian, a program run by raran88. The report is encrypted (X25519, AES-256-GCM) so that only it can read the content. It travels over the public notice board ntfy.sh, which sees your IP address and keeps messages for about 12 hours.
- **What happens with it:** the Guardian compares the report with the public chain and follows the coins. If the chain confirms the transfer, the addresses, amounts and transaction numbers also go to the Keryx team in a private Discord channel, so that somebody can act quickly. Discord keeps that message until somebody deletes it. Nothing is published.
- **How long:** the Guardian deletes the report seven days after the last movement of the coins. Its signed log keeps shortened addresses only.
- **The answer** (where the coins are) comes back the same way, encrypted for your PC. After a report, the Sentinel asks ntfy.sh for it, every minute in the first hour and every ten minutes after that, for up to eight days.
- The letter to the exchange is made on your PC. You send it yourself.

## Coin check

The COIN CHECK tab asks the Chain Review Guardian about the source code of a coin. **Nothing is sent unless you press "Check this coin".**

- **What is sent:** the name of the project at GitHub, the time, a random number, and a random key and address for the answer. Never your wallet address, your name or anything about your PC.
- **Spam protection:** before it sends the question, your PC solves a small puzzle for a few seconds. The time and the solution go along and can be read by the mailbox. They say nothing about you. No other service is involved.
- **To whom:** the Chain Review Guardian, a program run by raran88. The question is encrypted (X25519, AES-256-GCM) so that only it can read the content. It travels over a small mailbox of raran88 at Cloudflare (Cloudflare, Inc., USA), which sees your IP address and cannot read the content. The mailbox deletes the question as soon as it is answered and the answer after 12 hours. For a short time it counts in its working memory how many questions come from one address, so that nobody floods it. Technical logs of Cloudflare can contain the IP address for up to seven days.
- **What happens with it:** the Guardian reads the public source code at GitHub and sends facts back, encrypted for your PC. It does not learn who asked.
- **How long:** the Guardian deletes the question as soon as it is answered, after 12 hours at the latest. The random number stays for two days, so that no question counts twice. The result for a project is kept for six hours for further questions.
- **The answer:** the Sentinel asks the mailbox for it every 20 seconds in the first 15 minutes and every five minutes after that, for up to 12 hours.
- **Links** to GitHub and VirusTotal only open in your browser when you click them. The address of the VirusTotal link holds the checksum of the file.

## Support export

The support ZIP is created locally and never uploaded. Wallet addresses, IP addresses, user name and computer name are removed before it is written.

## Report a problem

The "Report a problem on GitHub" button only opens a link in your browser. The issue form is filled in with the Sentinel version, operating system, language, diagnosis and, after a crash, the error message – anonymized the same way as the support export. Nothing is sent until you press "Submit" on GitHub yourself, and you can edit or delete anything first. GitHub issues are public.

## Contact

Questions about privacy: open an issue at https://github.com/neuralmarscore/keryx-node-sentinel/issues or write to raran88 on Discord.

_Last updated: 2027-01-01_
