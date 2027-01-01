"""Recall: correct a derived memory. Semantic matching PROPOSES, provenance PROVES.

retraction_policy:
  "label_only"  (naive)    revoke the derived node; its evidence stays active.
  "provenance"  (governed) retract the supporting evidence (status retracted, never deleted), revoke the node,
                           check independent support, selectively replay affected decisions.
Everything else (event store, recompute, decision pipeline) is identical for both. No domain words here."""
from . import decide as cdecide
from . import embed, memory
from .memory import log

POLICIES = ("label_only", "provenance")


def propose(db, pack, scope_id, text, k=5):
    """Vector search over this scope's active memory descriptions. Returns candidates for a human to confirm."""
    qv = embed.embed([text])[0]
    return list(db.nodes.aggregate([
        {"$vectorSearch": {"index": "nodes_vec", "path": "embedding", "queryVector": qv, "numCandidates": 100,
                           "limit": k, "filter": {"pack_id": pack["pack_id"], "scope_id": scope_id,
                                                  "status": "active", "node_type": "memory"}}},
        {"$project": {"embedding": 0, "score": {"$meta": "vectorSearchScore"}}}]))


def trace(db, pack_id, scope_id, node_id):
    """Provenance: supporting events (upstream) and dependents (downstream) via $graphLookup on edges."""
    m = {"pack_id": pack_id, "scope_id": scope_id}
    evidence = [e["src"] for e in db.edges.find({**m, "dst": node_id, "relation": "evidence_of"}, {"src": 1})]
    down = list(db.edges.aggregate([
        {"$match": {**m, "src": {"$in": evidence + [node_id]}}},
        {"$graphLookup": {"from": "edges", "startWith": "$dst", "connectFromField": "dst", "connectToField": "src",
                          "as": "reach", "maxDepth": 2, "restrictSearchWithMatch": m}},
        {"$project": {"dst": 1, "reach.dst": 1}}]))
    reached = {d["dst"] for d in down} | {r["dst"] for d in down for r in d["reach"]}
    memories = sorted(x for x in reached if x.startswith("m:") and x != node_id)
    decisions = sorted(x for x in reached if x.startswith("d:"))
    return {"node": node_id, "evidence": evidence, "dependent_memories": memories, "dependent_decisions": decisions}


def recall(db, pack, scope_id, node_id, now, policy="provenance", reason="correction", replay=True):
    if policy not in POLICIES:
        raise ValueError(policy)
    pid = pack["pack_id"]
    t = trace(db, pack["pack_id"], scope_id, node_id)
    before = cdecide.decide(db, pack, scope_id, now, store=False, use_memory=True) if replay else None
    log(db, pid, scope_id, now, "recall_start", reason, node=node_id, policy=policy,
        potentially_affected=len(t["dependent_memories"]) + len(t["dependent_decisions"]))

    if policy == "provenance":
        db.events.update_many({"_id": {"$in": t["evidence"]}, "pack_id": pid, "scope_id": scope_id},
                              {"$set": {"status": "retracted", "retracted_at": now, "retracted_by": node_id}})
        log(db, pid, scope_id, now, "retract_evidence", reason, node=node_id, events=len(t["evidence"]))
        memory.recompute(db, pack, scope_id, now)  # repair: dependents lose the retracted support
    db.nodes.update_one({"_id": node_id}, {"$set": {"status": "revoked", "revoked_at": now}})
    log(db, pid, scope_id, now, "revoke", reason, node=node_id)

    # outcomes: potentially affected -> invalidated | still justified (independent support check)
    outcomes = {}
    for m in t["dependent_memories"]:
        n = db.nodes.find_one({"_id": m}, {"status": 1, "attrs": 1})
        ok = n and n["status"] == "active"
        outcomes[m] = "still_justified" if ok else "invalidated"
    act = db.decisions.find_one({"pack_id": pid, "scope_id": scope_id, "status": "active"}, sort=[("ts", -1)])
    live = {n["_id"] for n in memory.active_memory(db, pid, scope_id).values()}
    items = {}
    if act:
        for r in act["slate"]:
            if node_id in r["supported_by"] or set(r["supported_by"]) & set(t["dependent_memories"]):
                other = [s for s in r["supported_by"] if s != node_id and (s in live or s.startswith("directive:"))]
                items[r["entity"]] = "still_justified" if other else "invalidated"
    for k, v in {**outcomes, **{f"item:{e}": s for e, s in items.items()}}.items():
        log(db, pid, scope_id, now, "recall_outcome", v, node=node_id, dependent=k, policy=policy)

    after = None
    if replay and act:  # selective replay: only the decision(s) that depended on the recalled memory
        db.decisions.update_one({"_id": act["_id"]}, {"$set": {"status": "invalidated"}})
        after = cdecide.decide(db, pack, scope_id, now, use_memory=True, policy=policy)
    diff = None
    if before and after:
        b, a = [r["entity"] for r in before["slate"]], [r["entity"] for r in after["slate"]]
        diff = {"removed": [e for e in b if e not in a], "added": [e for e in a if e not in b]}
    log(db, pid, scope_id, now, "recall_done", reason, node=node_id, policy=policy)
    return {"trace": t, "memory_outcomes": outcomes, "item_outcomes": items, "slate_diff": diff,
            "before": before["slate"] if before else None, "after": after["slate"] if after else None}
