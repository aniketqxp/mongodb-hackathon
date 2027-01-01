"""Run the conformance suite. Usage: python -m harnesses.conformance [pack_id ...]
Runs each pack under the governed policy (activation gate) and under label_only (expected to fail 1 and 4).
Writes harnesses/conformance_log.txt."""
import sys
from pathlib import Path

from core import conformance, service

OUT = Path(__file__).with_name("conformance_log.txt")

if __name__ == "__main__":
    packs = sys.argv[1:] or [p["pack_id"] for p in service.database().packs.find({}, {"pack_id": 1})]
    out = []
    for pid in packs:
        pack = service.get_pack(pid)
        for policy in ("provenance", "label_only"):
            passed, lines = conformance.run(service.database(), pack, policy=policy)
            head = f"[{pid}] retraction_policy={policy}: {passed}/5" + (
                f" -> pack {'ACTIVE' if passed == 5 else 'BLOCKED'}" if policy == "provenance" else " (naive baseline)")
            out += [head, *lines, ""]
            print(head, *lines, "", sep="\n", flush=True)
    OUT.write_text("\n".join(out), encoding="utf-8")
