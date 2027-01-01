"""Compiler smoke: 4 admin sentences through the failover client; PIN rule; forget -> recall."""
from core import compiler, memory, service
from core import db as cdb
from harnesses import sim

db = service.database()
pack = service.get_pack(sim.PACK)
import json
for s in json.load(open("packs/fixture_video/fixture.json"))["scopes"]:
    memory.add_scope(db, pack, s["scope_id"], s["attrs"])
for text in ["No more Gotcha Gang for member_a until they're 10",
             "Show member_a more space videos for two weeks",
             "Forget the prank videos on member_a, those were someone else's",
             "block the slime channel"]:
    d = compiler.compile_directive(db, pack, text, author="admin", now=7)
    print(f"{text!r}\n   -> {d.get('status')} via {d.get('provider')}: {d.get('readback') or d.get('question') or d.get('errors')}")
    print("      target:", d.get("target"), "expiry:", d.get("expiry"))
last = db.directives.find_one({"status": "proposed", "type": "block"})
print("member PIN confirm:", compiler.confirm(db, pack, last["_id"], "0000", 7)["status"])
print("admin PIN confirm:", compiler.confirm(db, pack, last["_id"], "2468", 7)["status"])
