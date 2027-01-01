"""Pack schema (FROZEN 14:20, 8 slots) and declarative rule evaluation. Packs are data only.

Slots:
  entity_types       {type: {attrs: [..], levels: [attr..], describe: "template with {attr}", popularity_attr?}}
  signal_types       {signal: {sign: +1|-1, weight: float, confidence: 0..1}}
  derivation         {method: decayed_sum|latest|max, half_life: sessions, threshold: float, level_weights: {attr: w}}
  decision_types     {name: {entity_type, slate_size, candidates}}
  scope_key          string (what one scope is in domain words, e.g. "profile")
  roles              {role: {read: [..], write: [..]}}
  gate_rules         [{scope: {attr, op, value}, entity: {attr, op, value}, reason}]
  directive_bindings {block|boost|forget: {words: [..], targets: [attr..]}}
"""
import json
from pathlib import Path

SLOTS = ["entity_types", "signal_types", "derivation", "decision_types", "scope_key", "roles",
         "gate_rules", "directive_bindings"]
DERIVATIONS = {"decayed_sum", "latest", "max"}
OPS = {"eq", "ne", "in", "nin", "lt", "lte", "gt", "gte"}
PRIMITIVES = {"block", "boost", "forget"}


class PackError(ValueError):
    pass


def validate(pack):
    errs = []
    if not isinstance(pack.get("pack_id"), str):
        errs.append("pack_id missing")
    for s in SLOTS:
        if s not in pack:
            errs.append(f"slot missing: {s}")
    if errs:
        raise PackError("; ".join(errs))
    for t, et in pack["entity_types"].items():
        if not set(et.get("levels", [])) <= set(et.get("attrs", [])):
            errs.append(f"entity {t}: levels must be attrs")
    for n, sig in pack["signal_types"].items():
        if sig.get("sign") not in (1, -1) or not 0 <= sig.get("confidence", -1) <= 1:
            errs.append(f"signal {n}: sign must be +-1, confidence 0..1")
    if pack["derivation"].get("method") not in DERIVATIONS:
        errs.append("derivation.method must be one of " + ",".join(sorted(DERIVATIONS)))
    for d in pack["decision_types"].values():
        if d.get("entity_type") not in pack["entity_types"]:
            errs.append("decision entity_type unknown")
    for r in pack["gate_rules"]:
        for side in ("scope", "entity"):
            if r.get(side, {}).get("op") not in OPS:
                errs.append(f"gate rule {side}.op invalid")
    if not set(pack["directive_bindings"]) <= PRIMITIVES:
        errs.append("directive_bindings keys must be block/boost/forget")
    if errs:
        raise PackError("; ".join(errs))
    return pack


def load(path):
    return validate(json.loads(Path(path).read_text(encoding="utf-8")))


def test(cond, attrs):
    """Evaluate one declarative condition {attr, op, value} against a dict. Missing attr -> False."""
    if cond["attr"] not in attrs:
        return False
    a, op, v = attrs[cond["attr"]], cond["op"], cond["value"]
    return {"eq": lambda: a == v, "ne": lambda: a != v, "in": lambda: a in v, "nin": lambda: a not in v,
            "lt": lambda: a < v, "lte": lambda: a <= v, "gt": lambda: a > v, "gte": lambda: a >= v}[op]()


def gated(pack, scope_attrs, entity_attrs):
    """Return the reason if any gate rule applies (gate is a condition, evaluated before anything else)."""
    for r in pack["gate_rules"]:
        if test(r["scope"], scope_attrs) and test(r["entity"], entity_attrs):
            return r.get("reason", "gate")
    return None
