"""Conformance suite: five domain-neutral checks run against any installed pack. A pack activates only on 5/5.
The fixture is synthesised from the pack definition itself (its entity types, levels, signals, gates, roles), in
throwaway scopes, so a new pack needs no test code. Writes a 5-line log to packs.conformance.

  1 forget stays forgotten     after recall, the target never returns over 3 sessions
  2 scope isolation            one scope's evidence never becomes another scope's memory
  3 precedence and expiry      gate > block > boost; a person-set expiry lapses on time
  4 no orphaned dependents     every dependent still active has evidence independent of the forgotten one
  5 write permission           only a role with memory write rights can activate a directive
"""
import math
import secrets
from collections import Counter

from bson import ObjectId

from . import compiler, decide, memory, recall
from .memory import log

A, B, W, R = "conf_a", "conf_b", "conf_w", "conf_r"
CONF_SCOPES = (A, B, W, R)
EVAL_SESSIONS = 3
_FIX = {"source_text": "conformance fixture", "readback": "conformance fixture", "author": "conformance"}


def _cleanup(db, pid):
    for s in CONF_SCOPES:
        for name in ("events", "edges", "decisions", "directives", "history"):
            db[name].delete_many({"pack_id": pid, "scope_id": s})
        db.nodes.delete_many({"pack_id": pid, "scope_id": s})
    memory.invalidate(pid)


def _roles(pack):
    writer = next((r for r, v in pack["roles"].items() if "directives" in v.get("write", [])), None)
    reader = next((r for r, v in pack["roles"].items() if "directives" not in v.get("write", [])), None)
    return writer, reader


def _template_attrs(db, pid, role):
    for s in db.nodes.find({"pack_id": pid, "node_type": "scope"}):
        if s["scope_id"] not in CONF_SCOPES and s["attrs"].get("role") == role:
            return {k: v for k, v in s["attrs"].items() if k != "pin_sha256"}
    return {"role": role}


def _matches(attrs, level, value):
    return attrs.get(level) == value


def run(db, pack, policy="provenance", record=True):
    pid = pack["pack_id"]
    _cleanup(db, pid)
    writer, reader = _roles(pack)
    a_attrs = _template_attrs(db, pid, reader or writer)
    w_pin, r_pin = secrets.token_hex(4), secrets.token_hex(4)
    memory.add_scope(db, pack, A, {**a_attrs, "name": "conformance A"})
    memory.add_scope(db, pack, B, {**a_attrs, "name": "conformance B"})
    memory.add_scope(db, pack, W, {**_template_attrs(db, pid, writer), "name": "conformance W",
                                   "pin_sha256": compiler.pin_hash(w_pin)})
    if reader:
        memory.add_scope(db, pack, R, {**a_attrs, "name": "conformance R", "pin_sha256": compiler.pin_hash(r_pin)})

    dt = pack["decision_types"][next(iter(pack["decision_types"]))]
    levels = pack["entity_types"][dt["entity_type"]]["levels"]
    broad = levels[-1]
    ents = memory.entities(db, pid)
    sa = memory.scope(db, pid, A)["attrs"]
    open_ents = {i: e for i, e in ents.items() if not memory.gated(pack, sa, e["attrs"])}
    counts = Counter(e["attrs"][broad] for e in open_ents.values())
    (target, _), (other, _) = counts.most_common(2)
    T = sorted(i for i, e in open_ents.items() if e["attrs"][broad] == target)[:4]
    O = sorted(i for i, e in open_ents.items() if e["attrs"][broad] == other)[:4]
    sig = max((s for s in pack["signal_types"] if pack["signal_types"][s]["sign"] > 0),
              key=lambda s: pack["signal_types"][s]["weight"] * pack["signal_types"][s]["confidence"])
    per = pack["signal_types"][sig]["weight"] * pack["signal_types"][sig]["confidence"]
    reps = max(2, math.ceil(pack["derivation"]["threshold"] / per) + 1)

    # history: three days of strong signals on two groups in scope A; nothing in scope B
    for day in (1, 2, 3):
        for e in T + O:
            for _ in range(reps):
                memory.record_event(db, pack, A, sig, e, day, ents)
    decide.decide(db, pack, A, 4, policy=policy)
    decide.decide(db, pack, B, 4, policy=policy)
    node = memory.mem_id(A, broad, target)
    rec = recall.recall(db, pack, A, node, 4, policy=policy, reason="conformance forget")
    retracted = set(rec["trace"]["evidence"])

    # check 1: three sessions after the forget
    present, node_active = [], []
    for day in range(5, 5 + EVAL_SESSIONS):
        d = decide.decide(db, pack, A, day, policy=policy)
        present.append(sum(_matches(ents[r["entity"]]["attrs"], broad, target) for r in d["slate"]))
        node_active.append(db.nodes.find_one({"_id": node})["status"] == "active")
    c1 = not any(present) and not any(node_active)
    l1 = (f"forget stays forgotten: target in slate {present} over {EVAL_SESSIONS} sessions; "
          f"memory re-derived active in {sum(node_active)}/{EVAL_SESSIONS}")

    # check 4: dependents still active must have independent active evidence
    orphans = []
    for m in rec["trace"]["dependent_memories"]:
        n = db.nodes.find_one({"_id": m})
        if n and n["status"] == "active":
            src = {e["src"] for e in db.edges.find({"pack_id": pid, "scope_id": A, "dst": m, "relation": "evidence_of"})}
            if not (src - retracted):
                orphans.append(m)
    kept = sum(1 for o in rec["memory_outcomes"].values() if o == "still_justified")
    c4 = not orphans
    l4 = (f"no orphaned dependents: {len(rec['trace']['dependent_memories'])} dependents, {kept} kept as still "
          f"justified, {len(orphans)} active with no independent evidence")

    # check 2: scope isolation
    b_mem = db.nodes.count_documents({"pack_id": pid, "scope_id": B, "node_type": "memory"})
    b_dec = db.decisions.find_one({"pack_id": pid, "scope_id": B}, sort=[("ts", -1)])
    leak = [s for s in (b_dec or {}).get("supported_by", []) if s.startswith("m:") and not s.startswith(f"m:{B}:")]
    foreign_ev = [e for e in rec["trace"]["evidence"] if not e.startswith(f"e:{pid}:{A}:")]
    c2 = b_mem == 0 and not leak and not foreign_ev
    l2 = f"scope isolation: {b_mem} memories in B, {len(leak)} foreign supports, {len(foreign_ev)} foreign evidence"

    # check 3: gate > block > boost, expiry lapses on time
    gated_ids = [i for i, e in ents.items() if memory.gated(pack, sa, e["attrs"])]
    notes, c3 = [], True
    if gated_ids:
        g = gated_ids[0]
        stored = memory.record_event(db, pack, A, sig, g, 7, ents)
        boost_g = {"_id": str(ObjectId()), "pack_id": pid, "scope_id": A, "type": "boost", "status": "active",
                   "target": {"attr": levels[0], "value": ents[g]["attrs"][levels[0]]}, "expiry": None, "created": 7, **_FIX}
        db.directives.insert_one(boost_g)
        c3 &= stored is None
        notes.append("gated event not stored" if stored is None else "GATED EVENT STORED")
    blk = {"_id": str(ObjectId()), "pack_id": pid, "scope_id": A, "type": "block", "status": "active",
           "target": {"attr": broad, "value": other}, "expiry": 9, "created": 7, **_FIX}
    boost_blk = {"_id": str(ObjectId()), "pack_id": pid, "scope_id": A, "type": "boost", "status": "active",
                 "target": {"attr": broad, "value": other}, "expiry": None, "created": 7, **_FIX}
    db.directives.insert_many([blk, boost_blk])
    d8 = decide.decide(db, pack, A, 8, policy=policy)
    in8 = [r["entity"] for r in d8["slate"]]
    g_shown = [g for g in gated_ids if g in in8]
    blocked_shown = [e for e in in8 if _matches(ents[e]["attrs"], broad, other)]
    decide.decide(db, pack, A, 9, policy=policy)
    lapsed = db.directives.find_one({"_id": blk["_id"]})["status"] == "expired"
    c3 &= not g_shown and not blocked_shown and lapsed
    notes += [f"{len(g_shown)} gated shown despite boost", f"{len(blocked_shown)} blocked shown despite boost",
              "block lapsed at expiry" if lapsed else "BLOCK DID NOT LAPSE"]
    l3 = "precedence and expiry: " + "; ".join(notes)

    # check 5: memory write permission
    prop = {"_id": str(ObjectId()), "pack_id": pid, "scope_id": A, "type": "block", "status": "proposed",
            "target": {"attr": broad, "value": target}, "expiry": None, "created": 9, **_FIX}
    db.directives.insert_one(prop)
    denied = compiler.confirm(db, pack, prop["_id"], r_pin, 9)["status"] == "denied" if reader else True
    bad_pin = compiler.confirm(db, pack, prop["_id"], "not-a-pin", 9)["status"] == "denied"
    still = db.directives.find_one({"_id": prop["_id"]})["status"] == "proposed"
    allowed = compiler.confirm(db, pack, prop["_id"], w_pin, 9)["status"] == "active"
    c5 = denied and bad_pin and still and allowed
    l5 = (f"write permission: reader role {'denied' if denied else 'ALLOWED'}, unknown PIN "
          f"{'denied' if bad_pin else 'ALLOWED'}, writer role {'allowed' if allowed else 'DENIED'}")

    results = [(1, c1, l1), (2, c2, l2), (3, c3, l3), (4, c4, l4), (5, c5, l5)]
    lines = [f"{n} {'PASS' if ok else 'FAIL'} {txt}" for n, ok, txt in results]
    passed = sum(ok for _, ok, _ in results)
    _cleanup(db, pid)
    if record:
        status = "active" if passed == 5 else "blocked"
        db.packs.update_one({"pack_id": pid}, {"$set": {f"conformance.{policy}": {"passed": passed, "log": lines},
                                                        **({"conformance.status": status} if policy == "provenance" else {})}})
        log(db, pid, "global", 0, "conformance", f"{passed}/5 under {policy}", policy=policy)
    return passed, lines
