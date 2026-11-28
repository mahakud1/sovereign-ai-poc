"""Sovereign AI POC - offline document assistant for a (fictional) bank.

Run:  streamlit run app.py     (or double-click start.bat)
"""
import socket
import time

import pandas as pd
import streamlit as st

from common import load_config, path, ollama_client, get_collection
from rag import retrieve, stream_answer, is_hindi
import audit

st.set_page_config(page_title="Sovereign AI Assistant", page_icon="🛡️", layout="wide")
cfg = load_config()
client = ollama_client(cfg)

SAMPLE_QUESTIONS = [
    "How much notice must the Bank give to terminate the Nimbus contract for convenience?",
    "What is the maximum LTV for a home loan of Rs. 60 lakh?",
    "How often must a high-risk customer complete re-KYC?",
    "Within how many hours must a cyber incident be reported to CERT-In?",
    "Can I paste customer data into ChatGPT?",
    "एटीएम से पैसे नहीं निकले लेकिन खाते से कट गए, तो पैसे कब वापस मिलेंगे?",
    "अगर बैंक 30 दिनों में शिकायत का जवाब न दे तो ग्राहक क्या कर सकता है?",
]


# ------------------------------------------------------------------ status helpers
@st.cache_data(ttl=10, show_spinner=False)
def internet_available() -> bool:
    """Only used to show the Offline badge. Tries a 1.5s TCP connect; nothing is sent."""
    try:
        socket.create_connection(("1.1.1.1", 443), timeout=1.5).close()
        return True
    except OSError:
        return False


@st.cache_data(ttl=15, show_spinner=False)
def local_models() -> dict:
    try:
        return {m["model"]: m.get("size", 0) for m in client.list()["models"]}
    except Exception:
        return {}


def has_model(name, installed):
    return any(k == name or k == f"{name}:latest" for k in installed)


# ------------------------------------------------------------------ sidebar
installed = local_models()
with st.sidebar:
    st.markdown("## 🛡️ Sovereign AI")
    st.caption("Navbharat Demo Bank Ltd. *(fictional)*")

    online = internet_available()
    if online:
        st.warning("🌐 Internet: CONNECTED\n\nTurn Wi-Fi off to prove everything runs locally.")
    else:
        st.success("✅ OFFLINE MODE\n\nNo internet. All AI runs on this laptop.")

    if not installed:
        st.error("Ollama is not running. Start the Ollama app, then refresh.")

    labels = {m["label"]: m["name"] for m in cfg["models"]}
    choice = st.selectbox("Model", list(labels), help="Switch vendors with one click - no lock-in.")
    model = labels[choice]
    if installed and not has_model(model, installed):
        st.error(f"Model not downloaded. Run:  ollama pull {model}")

    try:
        n_chunks = get_collection(cfg).count()
    except Exception:
        n_chunks = 0
    docs = sorted(p.name for p in path(cfg, "docs").iterdir() if p.is_file())
    st.markdown(f"**Indexed documents** ({n_chunks} chunks)")
    for d in docs:
        st.caption(f"📄 {d}")
    if n_chunks == 0:
        st.error("Index is empty. Run:  python ingest.py")

    st.markdown("**Try asking**")
    for i, q in enumerate(SAMPLE_QUESTIONS):
        if st.button(q, key=f"sq{i}", width="stretch"):
            st.session_state.pending = q

    if st.button("🗑️ Clear chat", width="stretch"):
        st.session_state.messages = []

# ------------------------------------------------------------------ main
st.title("Confidential Document Assistant")
st.caption("Ask questions about internal bank policies in English or Hindi. "
           "Documents, model and answers never leave this machine.")

tab_chat, tab_audit, tab_arch = st.tabs(["💬 Chat", "📜 Audit log", "🏗️ Where your data goes"])

if "messages" not in st.session_state:
    st.session_state.messages = []


def render_sources(hits):
    with st.expander(f"📎 Sources ({len(hits)})"):
        for h in hits:
            st.markdown(f"**{h['source']}** · {h['location']} · relevance {h['score']}")
            st.caption(h["text"][:400] + ("…" if len(h["text"]) > 400 else ""))


with tab_chat:
    for m in st.session_state.messages:
        with st.chat_message(m["role"]):
            st.markdown(m["content"])
            if m.get("hits"):
                render_sources(m["hits"])
            if m.get("meta"):
                st.caption(m["meta"])

    question = st.chat_input("Ask about loan policy, KYC, IT security, vendor contract, or शिकायत नीति…")
    question = question or st.session_state.pop("pending", None)

    if question:
        st.session_state.messages.append({"role": "user", "content": question})
        with st.chat_message("user"):
            st.markdown(question)
        with st.chat_message("assistant"):
            try:
                t0 = time.time()
                with st.spinner("Searching local documents…" if not is_hindi(question) else "दस्तावेज़ खोजे जा रहे हैं…"):
                    hits = retrieve(cfg, question, client)
                stats = {"retrieval_s": round(time.time() - t0, 2)}
                text = st.write_stream(stream_answer(cfg, model, question, hits, client, stats))
                render_sources(hits)
                meta = (f"🖥️ {model} on localhost · search {stats['retrieval_s']}s · "
                        f"first word {stats.get('first_token_s')}s · total {stats.get('total_s')}s · "
                        f"{'offline' if not online else 'online'}")
                st.caption(meta)
                audit.log(question, text, model, hits, stats, offline=not online, cfg=cfg)
                st.session_state.messages.append({"role": "assistant", "content": text, "hits": hits, "meta": meta})
            except Exception as e:
                msg = str(e)
                if "Connection" in msg or "connect" in msg.lower():
                    msg = "Cannot reach Ollama on localhost. Make sure the Ollama app is running."
                st.error(f"⚠️ {msg}")

with tab_audit:
    st.subheader("Audit log - stored locally in data/audit.db")
    st.caption("Every question, answer, model and source is recorded on this machine for compliance review.")
    rows = audit.recent(cfg=cfg)
    if rows:
        df = pd.DataFrame(rows)
        df["offline"] = df["offline"].map({1: "yes", 0: "no"})
        st.dataframe(df, width="stretch", hide_index=True)
        st.download_button("⬇️ Export CSV", df.to_csv(index=False).encode("utf-8-sig"), "audit_log.csv", "text/csv")
    else:
        st.info("No questions asked yet.")

with tab_arch:
    st.subheader("Every component runs on this laptop")
    box = ("display:inline-block;padding:14px 16px;margin:4px;border-radius:10px;border:2px solid #2e7d32;"
           "background:#f1f8e9;color:#1b5e20;font-weight:600;text-align:center;min-width:150px")
    arrow = "<span style='font-size:22px;margin:0 6px;color:#555'>➜</span>"
    st.markdown(
        f"<div style='border:2px dashed #2e7d32;border-radius:14px;padding:18px'>"
        f"<div style='color:#2e7d32;font-weight:700;margin-bottom:10px'>🔒 THIS LAPTOP (127.0.0.1) - no cloud calls</div>"
        f"<span style='{box}'>👤 User<br><small>Browser UI</small></span>{arrow}"
        f"<span style='{box}'>🧭 Streamlit app<br><small>app.py</small></span>{arrow}"
        f"<span style='{box}'>🔎 Vector search<br><small>Chroma + bge-m3</small></span>{arrow}"
        f"<span style='{box}'>🧠 LLM<br><small>Ollama · {model}</small></span>{arrow}"
        f"<span style='{box}'>📜 Audit log<br><small>SQLite</small></span>"
        f"</div>"
        f"<div style='margin-top:10px;padding:10px;border:2px solid #c62828;border-radius:10px;color:#c62828;"
        f"display:inline-block'>☁️ Internet / external AI APIs - <b>not used</b></div>",
        unsafe_allow_html=True)

    st.markdown("#### Model provenance")
    mrows = []
    for m in cfg["models"] + [{"name": cfg["embedding_model"], "label": "Embeddings (search)",
                                 "origin": "BAAI (China)", "license": "MIT", "params": "568M"}]:
        size = next((v for k, v in installed.items() if k in (m["name"], f"{m['name']}:latest")), 0)
        mrows.append({"Model": m["name"], "Role": m["label"], "Developer / origin": m["origin"],
                      "License": m["license"], "Parameters": m["params"],
                      "Downloaded": f"{size / 1e9:.1f} GB" if size else "not found"})
    st.dataframe(pd.DataFrame(mrows), width="stretch", hide_index=True)
    st.caption("Open-weight models: the weights are stored locally, can be inspected and fine-tuned, "
               "and can be swapped for Indian-built models (e.g. Sarvam, BharatGen) without changing the app.")

    st.markdown("#### Sovereignty controls")
    st.markdown(
        "- **Data residency:** documents, vector index and audit log are stored in `data/` on this machine.\n"
        "- **No telemetry:** Streamlit usage stats and Chroma telemetry are disabled.\n"
        "- **Local inference:** Ollama serves models on `127.0.0.1:11434` only.\n"
        "- **Verifiable:** run `network_check.ps1` during the demo to show only localhost connections.\n"
        "- **Auditable:** every interaction is logged locally and exportable.")
