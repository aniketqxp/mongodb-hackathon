"""Set up collections + vector index and install the fixture pack. Usage: python -m harnesses.seed"""
import json
import sys
import time
from pathlib import Path

import core
from core import db as cdb

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = ROOT / "packs" / "fixture_video"


def install_fixture(database):
    pack = core.pack.load(FIXTURE / "pack.json")
    catalog = json.loads((FIXTURE / "catalog.json").read_text())
    scopes = json.loads((FIXTURE / "fixture.json").read_text())["scopes"]
    cdb.reset_pack_data(database, pack["pack_id"])
    core.install_pack(database, pack, catalog, scopes)
    return pack


if __name__ == "__main__":
    t0 = time.time()
    database = cdb.get_db()
    cdb.ensure_collections(database)
    print("collections + $jsonSchema validators: ok")
    pack = install_fixture(database)
    print(f"fixture pack installed: {database.nodes.count_documents({'pack_id': pack['pack_id'], 'node_type': 'entity'})} entities")
    ok = cdb.ensure_vector_index(database, wait="--no-wait" not in sys.argv)
    print("vector index queryable:", ok, f"({time.time() - t0:.0f}s)")
