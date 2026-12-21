# Diagnosis AI (optional)

[← Wiki home](Home.md) · [🇩🇪 Deutsch](de/Diagnosis-AI.md)

The rule-based diagnosis in **SETTINGS & INFO** always runs and needs no AI. Optionally a language model explains the findings in plain words and answers questions like “Why is my hashrate lower than yesterday?” or “Was last night stable?”. It answers in the language you picked.

## Set it up (one click)

Run once from the program folder:

- Windows: `setup-ai.bat`
- Linux: `bash setup-ai.sh`

It installs [Ollama](https://ollama.com) and a model. Afterwards the button **🩺 Explain with AI** becomes active.

Or install Ollama yourself and pull a model, for example `ollama pull qwen3:8b`. Models with 7–14 B parameters give useful answers.

## Settings

**SETTINGS & INFO** → **AI requests & diagnosis**:

- **Endpoint:** default `http://localhost:11434` (local Ollama). Any OpenAI-compatible endpoint works.
- **Model:** the name of a model you have pulled.
- **API key:** only for cloud services; never saved to disk.

## Privacy

Only anonymized facts are sent: hashrate, temperatures, peers, trends, a 24-hour summary. No wallet address, no IP, no user name. With a local model nothing leaves your PC. With a cloud endpoint the facts go to that provider.

## Tip

A model on the mining GPU competes with the miner. If your hashrate drops while the AI answers, run the model on the CPU or on another PC (enter that PC's address as endpoint).
