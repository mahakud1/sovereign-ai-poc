"""Retrieval + generation. All calls go to the local Ollama server."""
import re
import time

from common import load_config, get_collection, embed, ollama_client

SYSTEM_PROMPT = """You are a careful assistant for bank employees. Answer ONLY from the CONTEXT below, which comes from the bank's internal documents.
Rules:
- If the answer is not in the context, say: "I could not find this in the indexed documents." Do not guess.
- Be concise: 1-4 sentences or a short list. Quote exact numbers, limits and time periods.
- After each fact, cite its source in square brackets, e.g. [02_KYC_AML_SOP.pdf, page 2].
- Reply in the same language as the question (Hindi question -> Hindi answer, English question -> English answer)."""


def is_hindi(text: str) -> bool:
    return bool(re.search(r"[ऀ-ॿ]", text))


def retrieve(cfg, question, client=None, top_k=None):
    col = get_collection(cfg)
    if col.count() == 0:
        raise RuntimeError("The document index is empty. Run:  python ingest.py")
    q_emb = embed(cfg, [question], client)[0]
    res = col.query(query_embeddings=[q_emb], n_results=top_k or cfg["retrieval"]["top_k"])
    hits = []
    for doc, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0]):
        hits.append({"text": doc, "source": meta["source"], "location": meta["location"],
                     "score": round(1 - dist, 3)})
    return hits


def build_messages(question, hits):
    ctx = "\n\n".join(f"[{h['source']}, {h['location']}]\n{h['text']}" for h in hits)
    lang = "Answer in Hindi." if is_hindi(question) else "Answer in English."
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"CONTEXT:\n{ctx}\n\nQUESTION: {question}\n\n{lang}"},
    ]


def model_cfg(cfg, model_name):
    return next((m for m in cfg["models"] if m["name"] == model_name), {"name": model_name})


def stream_answer(cfg, model_name, question, hits, client=None, stats=None):
    """Yield answer text pieces as they are generated. Fills `stats` dict with timing."""
    client = client or ollama_client(cfg)
    g = cfg["generation"]
    kwargs = dict(model=model_name, messages=build_messages(question, hits), stream=True,
                  keep_alive=g["keep_alive"],
                  options={"temperature": g["temperature"], "num_ctx": g["num_ctx"]})
    if model_cfg(cfg, model_name).get("supports_thinking"):
        kwargs["think"] = False   # answer directly - no long hidden reasoning on CPU
    t0, first = time.time(), None
    for part in client.chat(**kwargs):
        piece = part["message"]["content"]
        if piece:
            if first is None:
                first = time.time() - t0
            yield piece
        if part.get("done") and stats is not None:
            stats.update(eval_count=part.get("eval_count"), prompt_eval_count=part.get("prompt_eval_count"))
    if stats is not None:
        stats.update(first_token_s=round(first or 0, 2), total_s=round(time.time() - t0, 2))


def answer(cfg, model_name, question, client=None):
    """Non-streaming helper (used by eval). Returns (answer_text, hits, stats)."""
    client = client or ollama_client(cfg)
    t0 = time.time()
    hits = retrieve(cfg, question, client)
    stats = {"retrieval_s": round(time.time() - t0, 2)}
    text = "".join(stream_answer(cfg, model_name, question, hits, client, stats))
    return text, hits, stats


if __name__ == "__main__":  # quick CLI test:  python rag.py "your question"
    import sys
    cfg = load_config()
    q = " ".join(sys.argv[1:]) or "What is the notice period for termination for convenience by the Bank?"
    m = cfg["models"][0]["name"]
    txt, hits, st = answer(cfg, m, q)
    print(txt, "\n\nSources:", [(h["source"], h["location"], h["score"]) for h in hits], "\n", st)
