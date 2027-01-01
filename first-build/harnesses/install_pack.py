"""Install any pack directory (pack.json + entities.json + scopes.json) through the core API.
Usage: python -m harnesses.install_pack packs/second_domain"""
import json
import sys
from pathlib import Path

import core
from core import db as cdb

if __name__ == "__main__":
    d = Path(sys.argv[1])
    database = cdb.get_db()
    cdb.ensure_collections(database)
    pack = core.pack.load(d / "pack.json")
    cdb.reset_pack_data(database, pack["pack_id"])
    core.install_pack(database, pack, json.loads((d / "entities.json").read_text()),
                      json.loads((d / "scopes.json").read_text())["scopes"])
    print(f"installed {pack['pack_id']}: conformance pending (run python -m harnesses.conformance {pack['pack_id']})")
