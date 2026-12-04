"""agri-kb: build and query the Chroma knowledge base.   agri-kb ingest | ensure | search "query" [-k 5] | stats

ensure = ingest only when the collection is empty, was built with another embedding, or the knowledge files changed (used at container start)."""
import argparse
import json

from agri.rag import store


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="agri-kb", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    ing = sub.add_parser("ingest"); ing.add_argument("--keep", action="store_true", help="upsert without wiping the collection first")
    s = sub.add_parser("search"); s.add_argument("query"); s.add_argument("-k", type=int, default=5); s.add_argument("--domain")
    sub.add_parser("stats")
    sub.add_parser("ensure")
    a = p.parse_args(argv)
    if a.cmd == "ingest":
        print("ingested", store.ingest(reset=not a.keep), "chunks")
    elif a.cmd == "search":
        for h in store.search(a.query, a.k, a.domain):
            print(f"{h['distance']:.3f}  {h['id']}  p.{h['metadata'].get('source_book_page', '-')}\n   {h['text'][:200]}")
    elif a.cmd == "ensure":
        st = store.status()
        if st["usable"]:
            print(f"knowledge base ok: {st['count']} chunks, embedding {st['app_uses']}")
        else:
            print(f"re-ingesting: count {st['count']}, built with {st['built_with']}, app uses {st['app_uses']}, files current {st['docs_current']}")
            print("ingested", store.ingest(reset=True), "chunks")
    else:
        print(json.dumps(store.status()))
    return 0
