"""Scripted fixture simulator (no LLM users). Behaviour is a fixed function of the script and the slate,
so every condition sees identical inputs; any difference comes from the memory policy alone."""
import json
from pathlib import Path

from core import service

FIXTURE = Path(__file__).resolve().parent.parent / "packs" / "fixture_video"
PACK = "fixture_video"


def load_script():
    return json.loads((FIXTURE / "fixture.json").read_text())["script"]


def play_day(script, scope_id, day, use_memory=True, policy=None, ents_by_series=None, cursor=None):
    """One day: session start (recompute + decide), scripted direct watches, slate-driven behaviour."""
    dec = service.run_session(PACK, scope_id, day, use_memory=use_memory, policy=policy)
    cursor = cursor if cursor is not None else {}
    for w in script["direct_watches"]:
        if w["day"] != day:
            continue
        vids = ents_by_series[w["series"]]
        for _ in range(w["n"]):
            i = cursor.get(w["series"], 0)
            cursor[w["series"]] = i + 1
            service.record_event(PACK, scope_id, w["type"], vids[i % len(vids)], day)
    b, interests = script["slate_behaviour"], script["own_interests"]
    for r in dec["slate"][: b["skip_otherwise_top_n"]]:
        cat = service.entity(PACK, r["entity"])["attrs"]["category"]
        etype = "watch_complete" if interests.get(cat, 0) >= b["watch_if_interest_at_least"] else "skip"
        service.record_event(PACK, scope_id, etype, r["entity"], day)
    for r in dec["slate"][: b["overnight_autoplay_top_n"]]:  # residual signal: autoplay keeps running
        service.record_event(PACK, scope_id, "autoplay", r["entity"], day)
    return dec


def series_index():
    db = service.database()
    out = {}
    for n in db.nodes.find({"pack_id": PACK, "node_type": "entity"}, {"attrs.series": 1}).sort("_id", 1):
        out.setdefault(n["attrs"]["series"], []).append(n["_id"])
    return out
