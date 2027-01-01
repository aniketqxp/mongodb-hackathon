"""Generic collections, $jsonSchema validation, indexes and the vector index. No domain words here."""
import time
from functools import lru_cache

from pymongo import ASCENDING, MongoClient
from pymongo.errors import CollectionInvalid, OperationFailure
from pymongo.operations import SearchIndexModel

from . import config

SCOPED = {"pack_id": {"bsonType": "string"}, "scope_id": {"bsonType": "string"}}

SCHEMAS = {
    "events": {
        "required": ["pack_id", "scope_id", "type", "entity_ref", "ts", "status"],
        "properties": {**SCOPED, "type": {"bsonType": "string"}, "entity_ref": {"bsonType": "string"},
                       "ts": {"bsonType": ["int", "long", "double", "date"]},
                       "status": {"enum": ["active", "retracted"]}},
    },
    "nodes": {
        "required": ["pack_id", "scope_id", "node_type", "attrs", "status"],
        "properties": {**SCOPED, "node_type": {"enum": ["entity", "memory", "scope"]}, "attrs": {"bsonType": "object"},
                       "status": {"enum": ["active", "dormant", "revoked", "expired"]},
                       "expiry": {"bsonType": ["null", "int", "long", "double", "date"]},
                       "embedding": {"bsonType": "array"}},
    },
    "edges": {
        "required": ["pack_id", "scope_id", "src", "dst", "relation"],
        "properties": {**SCOPED, "src": {"bsonType": "string"}, "dst": {"bsonType": "string"},
                       "relation": {"enum": ["evidence_of", "supports"]}},
    },
    "decisions": {
        "required": ["pack_id", "scope_id", "decision_type", "slate", "supported_by", "status"],
        "properties": {**SCOPED, "decision_type": {"bsonType": "string"}, "slate": {"bsonType": "array"},
                       "supported_by": {"bsonType": "array"},
                       "status": {"enum": ["active", "invalidated", "superseded"]}},
    },
    "directives": {
        "required": ["pack_id", "scope_id", "type", "target", "source_text", "readback", "author", "status"],
        "properties": {**SCOPED, "type": {"enum": ["block", "boost", "forget"]}, "target": {"bsonType": "object"},
                       "expiry": {"bsonType": ["null", "int", "long", "double", "date", "object"]},
                       "source_text": {"bsonType": "string"}, "readback": {"bsonType": "string"},
                       "author": {"bsonType": "string"},
                       "status": {"enum": ["proposed", "active", "expired", "rejected"]}},
    },
    "history": {
        "required": ["pack_id", "scope_id", "ts", "op", "reason"],
        "properties": {**SCOPED, "op": {"bsonType": "string"}, "reason": {"bsonType": "string"}},
    },
    "packs": {
        "required": ["pack_id", "definition", "conformance"],
        "properties": {"pack_id": {"bsonType": "string"}, "definition": {"bsonType": "object"},
                       "conformance": {"bsonType": "object"}},
    },
}

INDEXES = {
    "events": [[("pack_id", 1), ("scope_id", 1), ("status", 1)], [("entity_ref", 1)]],
    "nodes": [[("pack_id", 1), ("scope_id", 1), ("node_type", 1), ("status", 1)]],
    "edges": [[("pack_id", 1), ("scope_id", 1), ("src", 1)], [("pack_id", 1), ("scope_id", 1), ("dst", 1)]],
    "decisions": [[("pack_id", 1), ("scope_id", 1), ("ts", -1)]],
    "directives": [[("pack_id", 1), ("scope_id", 1), ("status", 1)]],
    "history": [[("pack_id", 1), ("scope_id", 1), ("ts", 1)]],
}


@lru_cache(maxsize=1)
def client():
    return MongoClient(config.require_uri(), appname="governed-memory", serverSelectionTimeoutMS=15000)


def get_db(name=None):
    return client()[name or config.DB_NAME]


def ensure_collections(db):
    existing = set(db.list_collection_names())
    for name, schema in SCHEMAS.items():
        validator = {"$jsonSchema": {"bsonType": "object", **schema}}
        if name in existing:
            db.command("collMod", name, validator=validator, validationLevel="strict")
        else:
            try:
                db.create_collection(name, validator=validator, validationLevel="strict")
            except CollectionInvalid:
                pass
    for name, idxs in INDEXES.items():
        for keys in idxs:
            db[name].create_index([(k, ASCENDING if d == 1 else -1) for k, d in keys])


def ensure_vector_index(db, dim=None, wait=True, timeout=180):
    dim = dim or config.EMBED_DIM
    nodes = db["nodes"]
    definition = {"fields": [
        {"type": "vector", "path": "embedding", "numDimensions": dim, "similarity": "cosine"},
        {"type": "filter", "path": "pack_id"}, {"type": "filter", "path": "scope_id"},
        {"type": "filter", "path": "status"}, {"type": "filter", "path": "node_type"},
    ]}
    current = {i["name"]: i for i in nodes.list_search_indexes()}
    if config.VECTOR_INDEX not in current:
        nodes.create_search_index(SearchIndexModel(definition=definition, name=config.VECTOR_INDEX, type="vectorSearch"))
    if not wait:
        return
    t0 = time.time()
    while time.time() - t0 < timeout:
        idx = {i["name"]: i for i in nodes.list_search_indexes()}.get(config.VECTOR_INDEX)
        if idx and idx.get("queryable"):
            return True
        time.sleep(3)
    return False


def reset_pack_data(db, pack_id):
    """Test/eval helper: drop one pack's rows (never touches other packs)."""
    for name in ("events", "nodes", "edges", "decisions", "directives", "history"):
        db[name].delete_many({"pack_id": pack_id})


def reset_scope(db, pack_id, scope_id):
    """Eval helper: clear one scope's memory state (events, memories, edges, decisions, directives, history)."""
    for name in ("events", "edges", "decisions", "directives", "history"):
        db[name].delete_many({"pack_id": pack_id, "scope_id": scope_id})
    db.nodes.delete_many({"pack_id": pack_id, "scope_id": scope_id, "node_type": "memory"})
