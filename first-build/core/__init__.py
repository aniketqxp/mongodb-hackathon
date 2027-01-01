"""Governed memory core. Domain-neutral: everything domain-specific arrives through a pack."""
from . import db, decide, embed, memory, pack  # noqa: F401


def install_pack(database, definition, entity_rows, scopes):
    """Register a pack, its entity nodes and its scopes. Conformance status starts as pending."""
    pack.validate(definition)
    database.packs.replace_one({"pack_id": definition["pack_id"]},
                               {"pack_id": definition["pack_id"], "definition": definition,
                                "conformance": {"status": "pending"}}, upsert=True)
    by_type = {}
    for r in entity_rows:
        by_type.setdefault(r.get("_type", next(iter(definition["entity_types"]))), []).append(
            {k: v for k, v in r.items() if k != "_type"})
    for t, rows in by_type.items():
        memory.load_entities(database, definition, rows, t)
    for s in scopes:
        memory.add_scope(database, definition, s["scope_id"], s["attrs"])
