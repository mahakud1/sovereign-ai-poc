"""Shared helpers: config loading, Ollama client, local vector store."""
import os
from pathlib import Path

# Make sure no library phones home (sovereignty: zero outbound telemetry).
os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")
os.environ.setdefault("HF_HUB_OFFLINE", "1")

import yaml
import chromadb
from chromadb.config import Settings
import ollama

ROOT = Path(__file__).resolve().parent
COLLECTION = "bank_docs"


def load_config() -> dict:
    with open(ROOT / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def path(cfg: dict, key: str) -> Path:
    return ROOT / cfg["paths"][key]


def ollama_client(cfg: dict) -> ollama.Client:
    return ollama.Client(host=cfg["ollama_host"])


def vector_store(cfg: dict):
    db_dir = path(cfg, "vector_db")
    db_dir.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(db_dir), settings=Settings(anonymized_telemetry=False))


def get_collection(cfg: dict, reset: bool = False):
    client = vector_store(cfg)
    if reset:
        try:
            client.delete_collection(COLLECTION)
        except Exception:
            pass
    # embedding_function=None: we always supply our own bge-m3 embeddings,
    # so Chroma never tries to download a default model from the internet.
    return client.get_or_create_collection(COLLECTION, embedding_function=None,
                                           metadata={"hnsw:space": "cosine"})


def embed(cfg: dict, texts: list[str], client: ollama.Client | None = None) -> list[list[float]]:
    client = client or ollama_client(cfg)
    resp = client.embed(model=cfg["embedding_model"], input=texts, keep_alive=cfg["generation"]["keep_alive"])
    return [list(v) for v in resp["embeddings"]]
