# Sovereign AI POC - Offline Confidential Document Assistant

An AI assistant that answers questions about a bank's internal policies **in English and Hindi**, entirely on this laptop: no cloud, no external API, no data leaving the machine.
The bank (Navbharat Demo Bank Ltd.), its vendor and all documents are **fictional**, so the demo is safe to show any client.

## 1. One-time setup (about 30 minutes, mostly downloads)

1. Install **Python 3.11 or 3.12** from python.org and tick **"Add python.exe to PATH"**.
2. Install **Ollama for Windows** from ollama.com and start it (llama icon in the system tray).
3. Open a terminal and download the models (about 8 GB in total):
   ```
   ollama pull qwen3:4b
   ollama pull mistral
   ollama pull bge-m3
   ```
   Optional higher-quality model, about 5 GB: `ollama pull qwen3:8b`
4. In this folder, double-click **`setup.bat`**. It creates `.venv` and installs the Python packages.
5. Double-click **`ingest.bat`**. It indexes the documents in `data\docs` and takes 1–3 minutes on CPU.

## 2. Run the app

Double-click **`start.bat`**. The browser opens at http://localhost:8501.
Run `ingest.bat` again whenever you add or change documents in `data\docs` (PDF, DOCX, TXT and MD are supported).

## 3. What's in the folder

| File | Purpose |
|---|---|
| `app.py` | Streamlit UI with three tabs: chat with citations, audit log, and data flow + model provenance |
| `rag.py` | Search + prompt + local LLM call. Quick test: `python rag.py "your question"` |
| `ingest.py` | Documents → chunks → bge-m3 embeddings → local Chroma DB |
| `audit.py` | SQLite log of every question and answer (`data\audit.db`) |
| `config.yaml` | Models, chunk size, number of chunks retrieved, etc. |
| `eval\` | 25-question test set + `eval.py` (run with `eval.bat`) |
| `network_check.ps1` | Live view of network connections, proving only localhost is used |
| `data\docs\` | 4 English PDFs + 1 Hindi DOCX (fictional) |

## 4. 5-minute client demo script

1. **Set the scene (30 s):** "These are confidential bank documents: lending policy, KYC SOP, IT security policy, a vendor contract and a Hindi grievance policy. Today staff either search PDFs by hand or are tempted to paste them into ChatGPT, which is a compliance breach."
2. **Contract lookup:** *"How much notice must the Bank give to terminate the Nimbus contract for convenience?"* → 90 days, with a citation. Open **Sources** to show the exact clause.
3. **Policy reasoning:** *"What is the maximum LTV for a home loan of Rs. 60 lakh?"* → 80%. It picks the right slab from a table.
4. **Hindi:** click the Hindi ATM question in the sidebar → it answers in Hindi (T+5 days, Rs. 100/day compensation).
5. **The sovereign moment:** **turn off Wi-Fi.** The badge turns green ("OFFLINE MODE"). Ask *"Within how many hours must a cyber incident be reported to CERT-In?"* It still answers.
6. **Proof:** run `network_check.ps1` in PowerShell, which shows localhost-only connections. Then open the **Audit log** tab, where every question is recorded locally and can be exported.
7. **No lock-in:** switch the model dropdown to Mistral and ask again. "Tomorrow this could be an Indian model like Sarvam, or your own fine-tuned model, without changing the app."
8. **Honesty check:** *"What is the bank's policy on cryptocurrency trading accounts?"* → "I could not find this…". It doesn't invent answers.

## 5. Before every demo

- Close Chrome tabs, Teams and other heavy apps (the models need about 6–8 GB of RAM).
- Plug in the charger and set Windows power mode to **Best performance**.
- Run `start.bat` 2 minutes early. It pre-loads the model so the first answer is fast.
- Ask one warm-up question before the client joins.
- Keep a screen recording of a perfect run as a backup.

## 6. Troubleshooting

| Problem | Fix |
|---|---|
| "Cannot reach Ollama" | Start the Ollama app from the Start menu. Check with `ollama list`. |
| "Model not downloaded" | `ollama pull <model name>` |
| "Index is empty" | Run `ingest.bat` |
| Answers are slow | Stay on qwen3:4b, close other apps, and lower `top_k` to 3 in `config.yaml` |
| Qwen writes `<think>` text | Update Ollama to the latest version (older versions ignore `think=False`) |
| `setup.bat` fails on chromadb | Use Python 3.11 or 3.12. If that doesn't help, install "Microsoft C++ Build Tools" |

## 7. Sovereignty controls built in

- Ollama serves the models only on `127.0.0.1:11434`. The Streamlit server binds to `127.0.0.1`.
- Streamlit usage statistics and Chroma telemetry are disabled. Chroma never downloads a default model, because we supply our own embeddings.
- Documents, the vector index and the audit log all stay in `data\`.
- All models are open-weight under the Apache 2.0 or MIT licence. Their origin is shown in the app, so you can be transparent about it with clients.

## 8. License

Licensed under the [MIT License](LICENSE). The code is free to use, modify and share. The models it runs have their own licences (see section 7).

---

Made by **Srinivas Mahakud**. If this helped, star the repo.
