"""Configuration. Secrets come from the environment (or an env file outside the repo) and are never logged."""
import os
from pathlib import Path

from dotenv import dotenv_values

_ROOT = Path(__file__).resolve().parent.parent


def _load_env_file():
    path = os.environ.get("GOVMEM_ENV_FILE") or str(_ROOT.parent / "atlas-credentials.env")
    if Path(path).exists():
        for k, v in dotenv_values(path).items():
            if v is not None and k not in os.environ:
                os.environ[k] = v
    local = _ROOT / ".env"
    if local.exists():
        for k, v in dotenv_values(local).items():
            if v is not None and k not in os.environ:
                os.environ[k] = v


_load_env_file()

MONGODB_URI = os.environ.get("MONGODB_URI", "")
DB_NAME = os.environ.get("GOVMEM_DB", "governed_memory")
EMBED_DIM = int(os.environ.get("GOVMEM_EMBED_DIM", "256"))
VECTOR_INDEX = "nodes_vec"


def require_uri():
    if not MONGODB_URI or "<" in MONGODB_URI:
        raise RuntimeError("MONGODB_URI is not set (env var or GOVMEM_ENV_FILE).")
    return MONGODB_URI
