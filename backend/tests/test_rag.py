import pytest

from agri.rag import store


@pytest.fixture(scope="module")
def kb(tmp_path_factory):
    import os

    from agri.config import get_settings
    os.environ["CHROMA_PATH"] = str(tmp_path_factory.mktemp("chroma"))
    os.environ["EMBEDDING_PROVIDER"] = "hash"
    get_settings.cache_clear()
    n = store.ingest()
    return n


def test_ingest_counts(kb):
    assert kb >= 124 and store.collection().count() == kb


def test_search_finds_relevant(kb):
    hits = store.search("urea conversion factor nitrogen to urea", k=5)
    assert hits and all("distance" in h for h in hits)
    hits = store.search("AWD tube trigger depth drainable porosity", k=3, domain="irrigation")
    assert hits and all(h["metadata"]["domain"] == "irrigation" for h in hits)


def test_hash_embeddings_deterministic():
    from agri.rag.embeddings import HashEmbeddings
    e = HashEmbeddings()
    assert e.embed_query("rice urea") == e.embed_query("rice urea")


def test_collection_from_another_embedding_is_refused_and_rebuilt(tmp_path):
    import os

    from agri.config import get_settings
    from agri.rag import cli
    old = {k: os.environ.get(k) for k in ("CHROMA_PATH", "EMBEDDING_PROVIDER")}
    os.environ["CHROMA_PATH"] = str(tmp_path)
    os.environ["EMBEDDING_PROVIDER"] = "hash"
    get_settings.cache_clear()
    real_load = store.load_documents
    try:
        # a collection built before the embedding tag existed (e.g. the old hash index in a Docker volume)
        old_col = store._client().create_collection(get_settings().chroma_collection, metadata={"hnsw:space": "cosine"})
        old_col.upsert(ids=["x"], documents=["x"], embeddings=[[0.1] * 384])
        assert store.status()["usable"] is False
        with pytest.raises(RuntimeError, match="re-ingest|agri-kb ingest"):
            store.search("urea")
        cli.main(["ensure"])  # rebuilds with the current embedding
        st = store.status()
        assert st["usable"] and st["built_with"] == "hash" and st["count"] >= 124
        assert store.search("urea", k=1)
        # an edited knowledge file makes the collection stale; ensure rebuilds it
        real = store.load_documents()
        store.load_documents = lambda: real + [{"id": "new:1", "text": "new rule", "metadata": {"domain": "irrigation"}}]
        assert store.status()["docs_current"] is False and store.status()["usable"] is False
        cli.main(["ensure"])
        assert store.status()["usable"] and store.status()["count"] == len(real) + 1
    finally:
        store.load_documents = real_load
        for k, v in old.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        get_settings.cache_clear()
