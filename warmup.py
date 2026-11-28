"""Load the default chat model and embedding model into memory so the first demo answer is fast."""
from common import load_config, ollama_client

cfg = load_config()
c = ollama_client(cfg)
try:
    c.generate(model=cfg["models"][0]["name"], prompt="hi", keep_alive="1h", options={"num_predict": 1})
    c.embed(model=cfg["embedding_model"], input=["warm up"], keep_alive="1h")
    print("Models loaded.")
except Exception as e:
    print(f"Warm-up skipped: {e}  (Is the Ollama app running?)")
