"""Chroma knowledge base: FRG-2024 chunks (data/knowledge/*.jsonl) and the irrigation equation notes."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import chromadb

from agri.config import get_settings
from agri.paths import KNOWLEDGE_DIR, ROOT
from agri.rag.embeddings import get_embeddings

BATCH = 64


def _client():
    p = Path(get_settings().chroma_path)
    if not p.is_absolute():
        p = ROOT / p
    p.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(p))


def embedding_tag() -> str:
    """Which embedding the app uses now. Stored on the collection at ingest: vectors from another embedding are not
    comparable (different size and meaning), so a collection built with another one must be re-ingested."""
    s = get_settings()
    return "hash" if s.embedding_provider == "hash" else f"{s.embedding_provider}:{s.gemini_embedding_model}"


def collection(reset: bool = False):
    c = _client()
    name = get_settings().chroma_collection
    if reset:
        try:
            c.delete_collection(name)
        except Exception:
            pass
    try:  # an existing collection keeps its own metadata (passing metadata here could overwrite the embedding tag)
        return c.get_collection(name)
    except Exception:
        return c.create_collection(name, metadata={"hnsw:space": "cosine", "embedding": embedding_tag(), "docs": docs_hash()})


def docs_hash(docs: list[dict] | None = None) -> str:
    """Fingerprint of the knowledge files: `ensure` re-ingests when they changed (a new or edited chunk)."""
    h = hashlib.sha256()
    for d in docs if docs is not None else load_documents():
        h.update(d["id"].encode() + b"\0" + d["text"].encode("utf-8") + b"\0")
    return h.hexdigest()[:16]


def status() -> dict:
    col = collection()
    built = (col.metadata or {}).get("embedding")  # None = built before the tag existed (unknown embedding)
    current = (col.metadata or {}).get("docs") == docs_hash()
    return {"collection": col.name, "count": col.count(), "built_with": built, "app_uses": embedding_tag(),
            "docs_current": current, "usable": col.count() > 0 and built == embedding_tag() and current}


def _clean(meta: dict) -> dict:
    return {k: (v if isinstance(v, (str, int, float, bool)) else json.dumps(v, ensure_ascii=False)) for k, v in meta.items() if v is not None}


def load_documents() -> list[dict]:
    docs: list[dict] = []
    for f in sorted(KNOWLEDGE_DIR.glob("*.jsonl")):
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                meta = {**r.get("metadata", {}), "type": r.get("type"), "file": f.name, "domain": "fertilizer"}
                docs.append({"id": f"{f.stem}:{r['id']}", "text": r["text"], "metadata": _clean(meta)})
    eq = ROOT / "docs" / "irrigation_equations.md"
    if eq.exists():
        parts = re.split(r"\n(?=## )", eq.read_text(encoding="utf-8"))
        for i, part in enumerate(p for p in parts if p.strip().startswith("## ")):
            title = part.splitlines()[0].lstrip("# ").strip()
            docs.append({"id": f"irrigation_equations:{i}", "text": part.strip(), "metadata":
                         _clean({"type": "irrigation_equations", "title": title, "domain": "irrigation", "file": eq.name,
                                 "source": "project guides: FAO-56 ET0, Kc/ETc, Field Water Balance"})})
    return docs


def ingest(reset: bool = True) -> int:
    docs = load_documents()
    if not reset and status()["built_with"] != embedding_tag():
        reset = True  # never mix vectors of two embeddings in one collection
    col = collection(reset=reset)
    emb = get_embeddings()
    for i in range(0, len(docs), BATCH):
        b = docs[i:i + BATCH]
        col.upsert(ids=[d["id"] for d in b], documents=[d["text"] for d in b], metadatas=[d["metadata"] for d in b],
                   embeddings=emb.embed_documents([d["text"] for d in b]))
    return len(docs)


def search(query: str, k: int = 5, domain: str | None = None) -> list[dict]:
    col = collection()
    if col.count() == 0:
        return []
    built = (col.metadata or {}).get("embedding")
    if built != embedding_tag():
        raise RuntimeError(f"knowledge base was built with embedding '{built}' but the app uses '{embedding_tag()}'; "
                           "run `agri-kb ingest` (Docker: restart the api container, it re-ingests)")
    kw = {"where": {"domain": domain}} if domain else {}
    r = col.query(query_embeddings=[get_embeddings().embed_query(query)], n_results=k, **kw)
    return [{"id": i, "text": t, "metadata": m, "distance": d}
            for i, t, m, d in zip(r["ids"][0], r["documents"][0], r["metadatas"][0], r["distances"][0])]
