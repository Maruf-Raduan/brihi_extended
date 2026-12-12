#!/bin/sh
# Migrate and seed the reference data (idempotent), build the knowledge base when it is empty, then start the API.
set -e
# SEED_DEMO=1 also adds the demo farmer and fields (the web demo-login button needs them)
if [ "${SEED_DEMO:-0}" = "1" ]; then agri-db setup --demo; else agri-db setup; fi
if [ "${AUTO_INGEST_KB:-1}" = "1" ]; then
  if [ "${EMBEDDING_PROVIDER:-gemini}" = "hash" ] || [ -n "${GOOGLE_API_KEY:-}" ]; then
    # (re)builds the knowledge base when it is empty, was built with another embedding, or the knowledge files changed
    agri-kb ensure || echo "knowledge-base ingest failed; chat search will be unavailable until it succeeds"
  else
    echo "GOOGLE_API_KEY not set: skipping knowledge-base ingest (chat will be unavailable)"
  fi
fi
exec "$@"
