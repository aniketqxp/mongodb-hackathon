"""Event store, derived memory (recompute), provenance edges and the append-only memory history.
Time is a logical clock `now` (integer days) supplied by the caller. No domain words here."""
from collections import defaultdict

from bson import ObjectId
from pymongo import UpdateOne

from . import embed
from .pack import gated

GLOBAL = "global"  # scope of shared entity nodes


def log(db, pack_id, scope_id, now, op, reason, **extra):
    db.history.insert_one({"pack_id": pack_id, "scope_id": scope_id, "ts": now, "op": op, "reason": reason, **extra})


def mem_id(scope_id, level, value):
    return f"m:{scope_id}:{level}:{value}"


_ENT, _SCOPE = {}, {}


def invalidate(pack_id):
    _ENT.pop(pack_id, None)
    for k in [k for k in _SCOPE if k[0] == pack_id]:
        _SCOPE.pop(k)


def entities(db, pack_id):
    """Shared entity nodes (read-mostly), cached per pack."""
    if pack_id not in _ENT:
        _ENT[pack_id] = {n["_id"]: n for n in db.nodes.find(
            {"pack_id": pack_id, "scope_id": GLOBAL, "node_type": "entity"}, {"embedding": 0})}
    return _ENT[pack_id]


def scope(db, pack_id, scope_id):
    if (pack_id, scope_id) not in _SCOPE:
        s = db.nodes.find_one({"_id": f"s:{pack_id}:{scope_id}"})
        if not s:
            raise KeyError(f"unknown scope {scope_id}")
        _SCOPE[(pack_id, scope_id)] = s
    return _SCOPE[(pack_id, scope_id)]


def load_entities(db, pack, rows, entity_type):
    invalidate(pack["pack_id"])
    """Upsert catalog rows as entity nodes with embeddings of their pack-described text."""
    et = pack["entity_types"][entity_type]
    texts = [et["describe"].format(**r) for r in rows]
    for r, t, e in zip(rows, texts, embed.embed(texts)):
        db.nodes.replace_one({"_id": r["id"]}, {
            "_id": r["id"], "pack_id": pack["pack_id"], "scope_id": GLOBAL, "node_type": "entity",
            "entity_type": entity_type, "attrs": {k: v for k, v in r.items() if k != "id"},
            "description": t, "status": "active", "expiry": None, "embedding": e}, upsert=True)


def add_scope(db, pack, scope_id, attrs):
    invalidate(pack["pack_id"])
    db.nodes.replace_one({"_id": f"s:{pack['pack_id']}:{scope_id}"}, {
        "_id": f"s:{pack['pack_id']}:{scope_id}", "pack_id": pack["pack_id"], "scope_id": scope_id,
        "node_type": "scope", "attrs": attrs, "status": "active", "expiry": None}, upsert=True)


def record_event(db, pack, scope_id, etype, entity_ref, now, ents=None):
    """Store one behavioural event. Gated events are logged in history only and never become memory."""
    pid = pack["pack_id"]
    if etype not in pack["signal_types"]:
        raise ValueError(f"unknown signal type {etype}")
    ents = ents or entities(db, pid)
    ent = ents[entity_ref]
    reason = gated(pack, scope(db, pid, scope_id)["attrs"], ent["attrs"])
    if reason:
        log(db, pid, scope_id, now, "gated_event", reason, entity_ref=entity_ref, type=etype)
        return None
    eid = f"e:{pid}:{scope_id}:{ObjectId()}"
    db.events.insert_one({"_id": eid, "pack_id": pid, "scope_id": scope_id, "type": etype,
                          "entity_ref": entity_ref, "ts": now, "status": "active"})
    return eid


def _contrib(pack, ev, now):
    sig = pack["signal_types"][ev["type"]]
    base = sig["sign"] * sig["weight"] * sig["confidence"]
    d = pack["derivation"]
    if d["method"] == "decayed_sum":
        return base * 0.5 ** ((now - ev["ts"]) / d.get("half_life", 7))
    return base


def recompute(db, pack, scope_id, now, ents=None):
    """Rebuild derived memory from ACTIVE events with the pack's derivation. Identical for every retraction
    policy. Status is a pure function of active evidence: a node that was revoked or expired while its evidence
    is still active is re-derived (logged as such). Only retracting the evidence keeps a memory down."""
    pid, d = pack["pack_id"], pack["derivation"]
    ents = ents or entities(db, pid)
    acc, latest, evid = defaultdict(float), {}, defaultdict(list)
    for ev in db.events.find({"pack_id": pid, "scope_id": scope_id, "status": "active"}).sort("ts", 1):
        ent = ents.get(ev["entity_ref"])
        if not ent:
            continue
        c = _contrib(pack, ev, now)
        for level in pack["entity_types"][ent["entity_type"]]["levels"]:
            key = (level, ent["attrs"][level])
            if d["method"] == "decayed_sum":
                acc[key] += c
            elif d["method"] == "max":
                acc[key] = max(acc[key], c)
            else:
                acc[key] = c
            if c > 0:
                evid[key].append((ev["_id"], round(c, 4)))
    existing = {n["_id"]: n for n in db.nodes.find({"pack_id": pid, "scope_id": scope_id, "node_type": "memory"},
                                                   {"embedding": 0})}
    descs = {k: f"{k[0]} {k[1]}" for k in acc}
    vecs = dict(zip(descs, embed.embed(list(descs.values())))) if descs else {}
    seen, ops = set(), []
    for (level, value), score in acc.items():
        nid = mem_id(scope_id, level, value)
        seen.add(nid)
        old = existing.get(nid)
        # status is a pure function of active evidence (same for every policy): a revoked label whose
        # evidence is still active is re-derived here; recall works by retracting the evidence instead.
        status = "active" if score >= d["threshold"] else "dormant"
        if not old or old["status"] != status:
            was_down = old and old["status"] in ("revoked", "expired")
            why = ("re-derived from active evidence" if status == "active" else "stays down") if was_down else "derived"
            log(db, pid, scope_id, now, "derive", f"{why}: {status} from {len(evid[(level, value)])} active events",
                node=nid, score=round(score, 3))
        ops.append(UpdateOne({"_id": nid}, {"$set": {
            "pack_id": pid, "scope_id": scope_id, "node_type": "memory", "status": status,
            "attrs": {"level": level, "value": value, "score": round(score, 4)},
            "description": descs[(level, value)], "embedding": vecs[(level, value)],
            "expiry": old.get("expiry") if old else None}}, upsert=True))
    for nid, old in existing.items():
        if nid not in seen and old["status"] != "dormant":
            ops.append(UpdateOne({"_id": nid}, {"$set": {"status": "dormant", "attrs.score": 0.0}}))
            log(db, pid, scope_id, now, "derive", "dormant: no active evidence", node=nid)
    if ops:
        db.nodes.bulk_write(ops, ordered=False)
    # provenance: event -> memory
    db.edges.delete_many({"pack_id": pid, "scope_id": scope_id, "relation": "evidence_of"})
    rows = [{"pack_id": pid, "scope_id": scope_id, "src": e, "dst": mem_id(scope_id, *k), "relation": "evidence_of",
             "weight": w} for k, lst in evid.items() for e, w in lst]
    if rows:
        db.edges.insert_many(rows)
    return {mem_id(scope_id, *k): v for k, v in acc.items()}


def active_memory(db, pack_id, scope_id):
    return {n["_id"]: n for n in db.nodes.find({"pack_id": pack_id, "scope_id": scope_id, "node_type": "memory",
                                                "status": "active"}, {"embedding": 0})}
