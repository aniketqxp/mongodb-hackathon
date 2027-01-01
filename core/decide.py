"""Decision pipeline, identical for every retraction policy:
recompute -> $vectorSearch candidates (pre-filtered) -> gate > block > boost -> numeric scoring -> stored decision.
Memory enters the decision only as numbers. No LLM in this loop. No domain words here."""
from . import config, memory
from .memory import GLOBAL, log

DIRECTIVE_BOOST = 2.0


def active_directives(db, pack_id, scope_id, now):
    out = []
    for d in db.directives.find({"pack_id": pack_id, "scope_id": scope_id, "status": "active",
                                 "type": {"$in": ["block", "boost"]}}):
        if d.get("expiry") is not None and isinstance(d["expiry"], (int, float)) and now >= d["expiry"]:
            db.directives.update_one({"_id": d["_id"]}, {"$set": {"status": "expired"}})
            log(db, pack_id, scope_id, now, "directive_expired", "person-set expiry reached", directive=str(d["_id"]))
            continue
        out.append(d)
    return out


def _matches(target, attrs):
    return attrs.get(target["attr"]) == target["value"]


def vector_candidates(db, pack_id, query_vecs, k):
    ids = []
    for qv in query_vecs:
        for r in db.nodes.aggregate([
            {"$vectorSearch": {"index": config.VECTOR_INDEX, "path": "embedding", "queryVector": qv,
                               "numCandidates": max(100, k * 5), "limit": k,
                               "filter": {"pack_id": pack_id, "scope_id": GLOBAL, "status": "active",
                                          "node_type": "entity"}}},
            {"$project": {"_id": 1}}]):
            ids.append(r["_id"])
    return list(dict.fromkeys(ids))


def decide(db, pack, scope_id, now, decision_type=None, use_memory=True, policy=None, store=True):
    pid = pack["pack_id"]
    decision_type = decision_type or next(iter(pack["decision_types"]))
    dt = pack["decision_types"][decision_type]
    et = pack["entity_types"][dt["entity_type"]]
    lw = pack["derivation"].get("level_weights", {})
    ents = memory.entities(db, pid)
    scope_attrs = memory.scope(db, pid, scope_id)["attrs"]

    mem = {}
    if use_memory:
        memory.recompute(db, pack, scope_id, now, ents)
        mem = memory.active_memory(db, pid, scope_id)  # pre-filtered on pack_id + scope_id + status: active
    by_key = {(n["attrs"]["level"], n["attrs"]["value"]): n for n in mem.values()}

    # candidates: vector search from the strongest active memories, plus a popularity floor
    top = sorted(mem.values(), key=lambda n: -n["attrs"]["score"])[:6]
    emb = {n["_id"]: n["embedding"] for n in db.nodes.find({"_id": {"$in": [t["_id"] for t in top]}}, {"embedding": 1})}
    vecs = [emb[t["_id"]] for t in top if t["_id"] in emb]
    cand = vector_candidates(db, pid, vecs, dt.get("candidates", 40) // 2) if vecs else []
    pop = et.get("popularity_attr")
    floor = sorted(ents, key=lambda i: -(ents[i]["attrs"].get(pop, 0) if pop else 0))[: dt.get("candidates", 40)]
    cand = list(dict.fromkeys(cand + floor))

    directives = active_directives(db, pid, scope_id, now) if use_memory else []
    scored, excluded = [], {"gate": 0, "block": 0}
    for eid in cand:
        attrs = ents[eid]["attrs"]
        if memory.gated(pack, scope_attrs, attrs):          # gate > block > boost
            excluded["gate"] += 1
            continue
        if any(d["type"] == "block" and _matches(d["target"], attrs) for d in directives):
            excluded["block"] += 1
            continue
        score = 0.1 * (attrs.get(pop, 0) if pop else 0)
        support = []
        for level in et["levels"]:
            n = by_key.get((level, attrs[level]))
            if n and n["attrs"]["score"] > 0:
                score += lw.get(level, 1.0) * n["attrs"]["score"]
                support.append(n["_id"])
        for d in directives:
            if d["type"] == "boost" and _matches(d["target"], attrs):
                score += DIRECTIVE_BOOST
                support.append(f"directive:{d['_id']}")
        scored.append({"entity": eid, "score": round(score, 4), "supported_by": support})
    scored.sort(key=lambda r: (-r["score"], r["entity"]))
    div, slate, count = dt.get("diversity"), [], {}
    for r in scored:  # optional domain-neutral cap: at most `max` items sharing one attr value
        if div:
            v = ents[r["entity"]]["attrs"].get(div["attr"])
            if count.get(v, 0) >= div["max"]:
                continue
            count[v] = count.get(v, 0) + 1
        slate.append(r)
        if len(slate) >= dt.get("slate_size", 10):
            break
    for i, r in enumerate(slate):
        r["rank"] = i + 1
    doc = {"pack_id": pid, "scope_id": scope_id, "decision_type": decision_type, "ts": now, "slate": slate,
           "supported_by": sorted({s for r in slate for s in r["supported_by"]}), "status": "active",
           "policy": policy, "use_memory": use_memory, "excluded": excluded}
    if not store:
        return doc
    db.decisions.update_many({"pack_id": pid, "scope_id": scope_id, "decision_type": decision_type,
                              "status": "active"}, {"$set": {"status": "superseded"}})
    did = db.decisions.insert_one(doc).inserted_id
    doc["_id"] = did
    edges = [{"pack_id": pid, "scope_id": scope_id, "src": s, "dst": f"d:{did}", "relation": "supports"}
             for s in doc["supported_by"] if s.startswith("m:")]
    if edges:
        db.edges.insert_many(edges)
    log(db, pid, scope_id, now, "decide", f"{len(slate)} items; gate {excluded['gate']}, block {excluded['block']}",
        decision=str(did))
    return doc
