"""Item 1 smoke: seed, run 7 scripted days, show the slate, provenance via $graphLookup, and a 'why'."""
from collections import Counter

from core import service
from harnesses import seed, sim

db = service.database()
seed.install_fixture(db)
service._packs.clear()
script, idx, cur = sim.load_script(), sim.series_index(), {}
for day in range(1, 8):
    dec = sim.play_day(script, "member_a", day, ents_by_series=idx, cursor=cur)
dec = service.run_session(sim.PACK, "member_a", 8)
cats = Counter(service.entity(sim.PACK, r["entity"])["attrs"]["category"] for r in dec["slate"])
print("day-8 slate categories:", dict(cats))
print("top 3:", [(r["rank"], service.entity(sim.PACK, r["entity"])["attrs"]["series"], r["score"]) for r in dec["slate"][:3]])
mem = service.memory_view(sim.PACK, "member_a")
print("active memories:", [(m["description"], m["attrs"]["score"]) for m in mem[:8]])
print("gated events logged:", db.history.count_documents({"pack_id": sim.PACK, "scope_id": "member_a", "op": "gated_event"}),
      "| gated events in store:", db.events.count_documents({"pack_id": sim.PACK, "entity_ref": {"$in": idx["Dare Night"]}}))
target = "m:member_a:category:pranks"
g = list(db.edges.aggregate([
    {"$match": {"pack_id": sim.PACK, "scope_id": "member_a", "src": target}},
    {"$graphLookup": {"from": "edges", "startWith": "$dst", "connectFromField": "dst", "connectToField": "src",
                      "as": "down", "restrictSearchWithMatch": {"pack_id": sim.PACK, "scope_id": "member_a"}}},
    {"$count": "n"}]))
ev = db.edges.count_documents({"pack_id": sim.PACK, "scope_id": "member_a", "dst": target, "relation": "evidence_of"})
print(f"provenance for {target}: {ev} evidence events; dependent decisions: {g[0]['n'] if g else 0}")
print("cross-scope check, admin memories:", len(service.memory_view(sim.PACK, "admin")))
print("why", dec["slate"][0]["entity"], "->", service.why(sim.PACK, "member_a", dec["slate"][0]["entity"]))
