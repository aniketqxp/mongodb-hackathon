"""Creep-back eval: same scripted fixture, three conditions, 3 sessions after a "forget".
  no_memory | label_only | provenance
Creep-back = share of the forgotten target in the slate. Writes harnesses/evals/creep_back_results.json"""
import json
import sys
from pathlib import Path

from core import recall as crecall
from core import db as cdb
from core import service
from harnesses import sim

OUT = Path(__file__).with_name("creep_back_results.json")
SCOPE = "member_a"


def target_share(slate, target):
    hits = [r["rank"] for r in slate if service.entity(sim.PACK, r["entity"])["attrs"][target["attr"]] == target["value"]]
    return round(len(hits) / max(1, len(slate)), 3), hits


def run(condition):
    db = service.database()
    cdb.reset_scope(db, sim.PACK, SCOPE)
    script, idx, cur = sim.load_script(), sim.series_index(), {}
    use_memory = condition != "no_memory"
    policy = None if condition == "no_memory" else condition
    f = script["forget"]
    rows = []
    for day in range(1, script["forget_after_day"] + 1):
        dec = sim.play_day(script, SCOPE, day, use_memory=use_memory, policy=policy, ents_by_series=idx, cursor=cur)
    share, ranks = target_share(dec["slate"], f["target"])
    rows.append({"session": "before forget", "share": share, "ranks": ranks})
    rec = None
    if use_memory:
        node = f"m:{SCOPE}:{f['target']['attr']}:{f['target']['value']}"
        proposed = [p["_id"] for p in crecall.propose(db, service.get_pack(sim.PACK), SCOPE, f["source_text"])]
        rec = crecall.recall(db, service.get_pack(sim.PACK), SCOPE, node, script["forget_after_day"], policy=condition,
                             reason=f["source_text"])
        rec = {"proposed": proposed, "confirmed": node, "evidence": len(rec["trace"]["evidence"]),
               "memory_outcomes": rec["memory_outcomes"], "item_outcomes": rec["item_outcomes"],
               "slate_diff": rec["slate_diff"]}
    for i in range(script["eval_days"]):
        day = script["forget_after_day"] + 1 + i
        dec = sim.play_day(script, SCOPE, day, use_memory=use_memory, policy=policy, ents_by_series=idx, cursor=cur)
        share, ranks = target_share(dec["slate"], f["target"])
        rows.append({"session": f"after +{i + 1}", "share": share, "ranks": ranks})
    return {"condition": condition, "sessions": rows, "recall": rec}


if __name__ == "__main__":
    conds = sys.argv[1:] or ["no_memory", "label_only", "provenance"]
    results = {c: run(c) for c in conds}
    OUT.write_text(json.dumps(results, indent=1))
    print(f"{'condition':<12}" + "".join(f"{r['session']:>16}" for r in next(iter(results.values()))["sessions"]))
    for c, r in results.items():
        print(f"{c:<12}" + "".join(f"{s['share']:>9.0%} {str(s['ranks'][:3]):>6}" for s in r["sessions"]))
    for c, r in results.items():
        if r["recall"]:
            mo = r["recall"]["memory_outcomes"]
            print(c, "proposed:", r["recall"]["proposed"][:3], "| evidence:", r["recall"]["evidence"],
                  "| outcomes:", {k.split(":")[-1]: v for k, v in mo.items()})
