"""Public surface of the core. Harnesses and the HTTP API call only this module."""
from . import db as cdb
from . import decide as cdecide
from . import memory, pack as cpack

_packs = {}


def database():
    return cdb.get_db()


def get_pack(pack_id):
    if pack_id not in _packs:
        doc = database().packs.find_one({"pack_id": pack_id})
        if not doc:
            raise KeyError(f"pack {pack_id} not installed")
        _packs[pack_id] = cpack.validate(doc["definition"])
    return _packs[pack_id]


def record_event(pack_id, scope_id, etype, entity_ref, now):
    return memory.record_event(database(), get_pack(pack_id), scope_id, etype, entity_ref, now)


def run_session(pack_id, scope_id, now, use_memory=True, policy=None):
    """Session start: recompute derived memory, then decide. Same steps for every policy."""
    return cdecide.decide(database(), get_pack(pack_id), scope_id, now, use_memory=use_memory, policy=policy)


def entity(pack_id, entity_id):
    return memory.entities(database(), pack_id).get(entity_id)


def entities_where(pack_id, attr, value):
    return [n["_id"] for n in database().nodes.find(
        {"pack_id": pack_id, "scope_id": memory.GLOBAL, "node_type": "entity", f"attrs.{attr}": value},
        {"_id": 1}).sort("_id", 1)]


def memory_view(pack_id, scope_id, include_inactive=False):
    q = {"pack_id": pack_id, "scope_id": scope_id, "node_type": "memory"}
    if not include_inactive:
        q["status"] = "active"
    return list(database().nodes.find(q, {"embedding": 0}).sort("attrs.score", -1))


def history(pack_id, scope_id, limit=200):
    return list(database().history.find({"pack_id": pack_id, "scope_id": scope_id}, {"_id": 0})
                .sort([("ts", -1), ("_id", -1)]).limit(limit))


def why(pack_id, scope_id, entity_id):
    """'Why this?' for one slate item: the memories that supported it and their active evidence count."""
    db = database()
    dec = db.decisions.find_one({"pack_id": pack_id, "scope_id": scope_id, "status": "active"}, sort=[("ts", -1)])
    row = next((r for r in (dec or {}).get("slate", []) if r["entity"] == entity_id), None)
    if not row:
        return None
    out = []
    for nid in row["supported_by"]:
        if nid.startswith("m:"):
            n = db.nodes.find_one({"_id": nid}, {"embedding": 0})
            ev = db.edges.count_documents({"pack_id": pack_id, "scope_id": scope_id, "dst": nid,
                                           "relation": "evidence_of"})
            out.append({"memory": n["description"], "score": n["attrs"]["score"], "evidence": ev})
        else:
            out.append({"directive": nid})
    return {"entity": entity_id, "rank": row["rank"], "because": out}


# --- governance surface (used by the HTTP harness) -------------------------------------------------
def compile_directive(pack_id, text, author, now):
    from . import compiler
    return compiler.compile_directive(database(), get_pack(pack_id), text, author, now)


def confirm_directive(pack_id, directive_id, pin, now, policy="provenance"):
    from . import compiler
    return compiler.confirm(database(), get_pack(pack_id), directive_id, pin, now, policy=policy)


def reject_directive(pack_id, directive_id, now):
    db = database()
    d = db.directives.find_one_and_update({"_id": directive_id, "pack_id": pack_id, "status": "proposed"},
                                          {"$set": {"status": "rejected"}})
    if d:
        memory.log(db, pack_id, d["scope_id"], now, "directive_rejected", d.get("readback", ""), directive=directive_id)
    return bool(d)


def propose_recall(pack_id, scope_id, text, k=5):
    from . import recall
    return recall.propose(database(), get_pack(pack_id), scope_id, text, k)


def trace(pack_id, scope_id, node_id):
    from . import recall
    return recall.trace(database(), pack_id, scope_id, node_id)


def recall(pack_id, scope_id, node_id, now, policy="provenance", reason="correction"):
    from . import recall as crecall
    return crecall.recall(database(), get_pack(pack_id), scope_id, node_id, now, policy=policy, reason=reason)


def directives(pack_id, scope_id=None):
    q = {"pack_id": pack_id}
    if scope_id:
        q["scope_id"] = scope_id
    return list(database().directives.find(q).sort("created", -1))


def scopes(pack_id):
    return [{"scope_id": s["scope_id"], "attrs": {k: v for k, v in s["attrs"].items() if k != "pin_sha256"}}
            for s in database().nodes.find({"pack_id": pack_id, "node_type": "scope"})]


def active_decision(pack_id, scope_id):
    return database().decisions.find_one({"pack_id": pack_id, "scope_id": scope_id, "status": "active"},
                                         sort=[("ts", -1)])


def evidence_counts(pack_id, scope_id):
    """Active vs retracted events per memory node (for the provenance view)."""
    db = database()
    out = {}
    for e in db.edges.find({"pack_id": pack_id, "scope_id": scope_id, "relation": "evidence_of"}, {"dst": 1}):
        out[e["dst"]] = out.get(e["dst"], 0) + 1
    return out


def event_totals(pack_id, scope_id):
    db = database()
    return {s: db.events.count_documents({"pack_id": pack_id, "scope_id": scope_id, "status": s})
            for s in ("active", "retracted")}
