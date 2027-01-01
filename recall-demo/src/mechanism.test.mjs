import test from "node:test";
import assert from "node:assert/strict";
import {
  NODES,
  JUSTIFICATIONS,
  EDGES,
  LANES,
  CORRECTION,
  CORRECTIONS,
  CASCADE,
  REEVAL,
  UNREACHED,
  NAIVE_STALE,
  applyCorrections,
  actionsFor,
  relationsFor,
} from "./mechanism.js";

test("baseline graph has valid nodes, justifications, and edges", () => {
  const nodeIds = Object.keys(NODES);
  assert.equal(nodeIds.length, 8);
  assert.equal(EDGES.length, 8);
  for (const [to, js] of Object.entries(JUSTIFICATIONS)) {
    assert.ok(to in NODES, `justification target ${to} must exist`);
    for (const supports of js) {
      for (const from of supports) {
        assert.ok(from in NODES, `support ${from} must exist`);
      }
    }
  }
});

test("single correction M1 traces cascade, preserves backup support, and leaves X3 untouched", () => {
  assert.deepEqual(CASCADE, { M1: 0, D1: 1, D2: 2, X2: 2, X1: 3 });
  assert.deepEqual(REEVAL.order, ["D1", "D2", "X2", "X1"]);

  // Invalidated strictly because no independent justification holds
  assert.equal(REEVAL.results.D1.status, "invalid");
  assert.deepEqual(REEVAL.results.D1.lost, ["M1"]);

  assert.equal(REEVAL.results.D2.status, "invalid");
  assert.deepEqual(REEVAL.results.D2.lost, ["D1"]);

  assert.equal(REEVAL.results.X1.status, "invalid");
  assert.deepEqual(REEVAL.results.X1.lost, ["D2"]);

  // X2 survives via independent justification [M2, M3]
  assert.equal(REEVAL.results.X2.status, "justified");
  assert.deepEqual(REEVAL.results.X2.via, ["M2", "M3"]);
  assert.equal(REEVAL.results.X2.lostJustification, 0);

  // Unreached nodes stay untouched (including unrelated decision X3)
  assert.deepEqual(UNREACHED.sort(), ["M2", "M3", "X3"]);
});

test("naive deletion leaves exactly the invalidated dependents silently stale", () => {
  assert.deepEqual([...NAIVE_STALE].sort(), ["D1", "D2", "X1"]);
});

test("re-applying the same correction M1 is strictly idempotent", () => {
  const once = applyCorrections([CORRECTION.target]);
  const twice = applyCorrections([CORRECTION.target, CORRECTION.target]);
  assert.equal(once.duplicateCount, 0);
  assert.equal(twice.duplicateCount, 1);
  assert.deepEqual(twice.corrected, once.corrected);
  assert.deepEqual(twice.depth, once.depth);
  assert.deepEqual(twice.order, once.order);
  assert.deepEqual(twice.results, once.results);
  assert.deepEqual(twice.invalid, once.invalid);
  assert.deepEqual(twice.justified, once.justified);
  assert.deepEqual(twice.unreached, once.unreached);
});

test("repeat correction M1 + M2 invalidates X2 backup support while X3 remains untouched", () => {
  assert.ok("M2" in CORRECTIONS);
  const m1m2 = applyCorrections(["M1", "M2"]);
  const m2m1 = applyCorrections(["M2", "M1"]);

  // Order-independent determinism
  assert.deepEqual(m1m2, m2m1);

  assert.deepEqual(m1m2.corrected, ["M1", "M2"]);
  assert.deepEqual([...m1m2.invalid].sort(), ["D1", "D2", "X1", "X2"]);
  assert.deepEqual(m1m2.justified, []);
  assert.deepEqual(m1m2.unreached, ["M3", "X3"]);

  // Provenance reflects both lost roots for D2 and X2
  assert.deepEqual(m1m2.results.D2.lost, ["D1", "M2"]);
  assert.deepEqual(m1m2.results.X2.lost, ["D1", "M2"]);

  // Action summary reflects X2 status change
  assert.equal(actionsFor(["M1"]).X2.tone, "justified");
  assert.equal(actionsFor(["M1", "M2"]).X2.tone, "invalid");
});

test("LANES partitions every graph node exactly once", () => {
  const laneIds = LANES.flatMap((l) => l.ids).sort();
  assert.deepEqual(laneIds, Object.keys(NODES).sort());
  assert.deepEqual(LANES.map((l) => l.key), ["memory", "inference", "decision"]);
});

test("relationsFor preserves incoming justification groups and outgoing links across M1 and M1+M2", () => {
  const x2M1 = relationsFor("X2", ["M1"]);
  assert.equal(x2M1.incoming.length, 2);
  assert.equal(x2M1.incoming[0].holding, false);
  assert.deepEqual(x2M1.incoming[0].supports, [{ id: "D1", valid: false }]);
  assert.equal(x2M1.incoming[1].holding, true);
  assert.deepEqual(x2M1.incoming[1].supports, [
    { id: "M2", valid: true },
    { id: "M3", valid: true },
  ]);
  assert.deepEqual(x2M1.outgoing, []);

  // Accepting pre-computed state matches array input deterministically
  const m1m2State = applyCorrections(["M1", "M2"]);
  assert.deepEqual(relationsFor("X2", m1m2State), relationsFor("X2", ["M1", "M2"]));
  const x2M1M2 = relationsFor("X2", m1m2State);
  assert.equal(x2M1M2.incoming[0].holding, false);
  assert.equal(x2M1M2.incoming[1].holding, false);
  assert.deepEqual(x2M1M2.incoming[1].supports, [
    { id: "M2", valid: false },
    { id: "M3", valid: true },
  ]);

  // Outgoing links preserved for root and untouched nodes
  assert.deepEqual(relationsFor("M1", ["M1"]).outgoing, ["D1"]);
  assert.deepEqual(relationsFor("M3", m1m2State).outgoing, ["X2", "X3"]);
});
