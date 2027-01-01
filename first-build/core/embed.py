"""Embeddings. Voyage when VOYAGE_API_KEY is set; otherwise a deterministic local feature-hashing
embedder so the pipeline runs offline at $0. Embeddings are cached on disk by text."""
import hashlib
import json
import os
import re
from pathlib import Path

import numpy as np

from . import config

_CACHE_PATH = Path(__file__).resolve().parent.parent / ".cache" / "embeddings.json"
_cache = None


def provider():
    # explicit opt-in so the vector index dimension never changes underneath a running demo
    return "voyage" if os.environ.get("GOVMEM_EMBEDDER") == "voyage" and os.environ.get("VOYAGE_API_KEY") else "local-hash-v2"


def _load():
    global _cache
    if _cache is None:
        _cache = json.loads(_CACHE_PATH.read_text()) if _CACHE_PATH.exists() else {}
    return _cache


def _save():
    _CACHE_PATH.parent.mkdir(exist_ok=True)
    _CACHE_PATH.write_text(json.dumps(_cache))


def _hash_embed(text, dim):
    toks = [t[:-1] if len(t) > 3 and t.endswith("s") else t for t in re.findall(r"[a-z0-9]+", text.lower())]
    feats = toks + [f"{a}_{b}" for a, b in zip(toks, toks[1:])]
    v = np.zeros(dim)
    for f in feats:
        h = int(hashlib.md5(f.encode()).hexdigest(), 16)
        v[h % dim] += 1.0 if (h >> 64) % 2 else -1.0
    n = np.linalg.norm(v)
    return (v / n if n else v).round(5).tolist()


def _voyage(texts):
    import httpx
    r = httpx.post("https://api.voyageai.com/v1/embeddings", timeout=30,
                   headers={"Authorization": f"Bearer {os.environ['VOYAGE_API_KEY']}"},
                   json={"input": texts, "model": os.environ.get("VOYAGE_MODEL", "voyage-3.5-lite"),
                         "output_dimension": config.EMBED_DIM})
    r.raise_for_status()
    return [d["embedding"] for d in r.json()["data"]]


def embed(texts):
    cache = _load()
    p = provider()
    key = lambda t: f"{p}:{config.EMBED_DIM}:{t}"
    missing = [t for t in dict.fromkeys(texts) if key(t) not in cache]
    if missing:
        if p == "voyage":
            for i in range(0, len(missing), 64):
                for t, e in zip(missing[i:i + 64], _voyage(missing[i:i + 64])):
                    cache[key(t)] = e
        else:
            for t in missing:
                cache[key(t)] = _hash_embed(t, config.EMBED_DIM)
        _save()
    return [cache[key(t)] for t in texts]
