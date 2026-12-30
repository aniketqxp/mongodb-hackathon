// Recall, simulated. Synthetic scenario + the actual shape of the mechanism:
//   1. a correction marks a memory as corrected (tombstone, never deleted)
//   2. trace: walk dependency links forward from corrected roots -> "potentially affected", with hop depth
//   3. re-evaluate in topological dependency order: an item stays valid if ANY of its justifications
//      has ALL of its supports still valid (truth-maintenance rule)
//   4. repeat corrections are idempotent (duplicate root) and cumulative (new root re-evaluates)
// Nothing here talks to a database or a model; the UI just renders these results.

export const NODES = {
  M1: { kind: "memory", title: "Supplier A is ISO 13485 certified", note: "From supplier email, Jan 12", x: 30, y: 60 },
  M2: { kind: "memory", title: "Supplier A delivers in 3 days", note: "From order history", x: 30, y: 270 },
  M3: { kind: "memory", title: "Supplier A has the lowest quote", note: "From quote, Feb 2", x: 30, y: 470 },
  D1: { kind: "inference", title: "Supplier A is approved for medical parts", note: "Inferred", x: 330, y: 60 },
  D2: { kind: "inference", title: "Supplier A is the best medical-parts vendor", note: "Inferred", x: 630, y: 270 },
  X2: { kind: "decision", title: "Keep Supplier A on the preferred list", note: "Decided Feb 9", x: 930, y: 60 },
  X1: { kind: "decision", title: "Send medical order #4821 to Supplier A", note: "Decided Feb 14", x: 930, y: 270 },
  X3: { kind: "decision", title: "Order packaging from Supplier A", note: "Decided Feb 15", x: 930, y: 470 },
};

// Each item lists its justifications; each justification is a set of supports that must all hold.
export const JUSTIFICATIONS = {
  D1: [["M1"]],
  D2: [["D1", "M2"]],
  X1: [["D2"]],
  X2: [["D1"], ["M2", "M3"]],
  X3: [["M3"]],
};

export const CORRECTIONS = {
  M1: {
    target: "M1",
    source: "Certification registry",
    text: "Certificate for Supplier A expired on Mar 3",
    shortNote: "Registry: expired Mar 3",
    badge: "expired",
  },
  M2: {
    target: "M2",
    source: "Carrier telemetry",
    text: "Average delivery slipped from 3 days to 11 days",
    shortNote: "Telemetry: slipped to 11 days",
    badge: "delayed",
  },
};

export const CORRECTION = CORRECTIONS.M1;

export const EDGES = Object.entries(JUSTIFICATIONS).flatMap(([to, js]) =>
  js.flatMap((supports, j) => supports.map((from) => ({ id: `${from}-${to}`, from, to, j, multi: js.length > 1 }))));

// Breadth-first trace downstream from one or more corrected roots; depth = min hops from any root.
export function traceCascade(starts) {
  const roots = Array.isArray(starts) ? starts : [starts];
  const uniqueRoots = [...new Set(roots)].filter((id) => id in NODES).sort();
  const depth = {};
  const queue = [];
  for (const r of uniqueRoots) {
    depth[r] = 0;
    queue.push(r);
  }
  while (queue.length) {
    const n = queue.shift();
    for (const e of EDGES) {
      if (e.from === n && !(e.to in depth)) {
        depth[e.to] = depth[n] + 1;
        queue.push(e.to);
      }
    }
  }
  return depth;
}

// Deterministic topological order for nodes reachable from corrected roots (excluding roots),
// breaking ties by hop depth then id so presentation matches BFS wave order.
function topologicalOrder(targets, depth) {
  const targetSet = new Set(targets);
  const indeg = Object.fromEntries(targets.map((id) => [id, 0]));
  for (const e of EDGES) {
    if (targetSet.has(e.from) && targetSet.has(e.to)) {
      indeg[e.to] += 1;
    }
  }
  const byWave = (a, b) => (depth[a] - depth[b]) || a.localeCompare(b);
  const ready = targets.filter((id) => indeg[id] === 0).sort(byWave);
  const order = [];
  while (ready.length) {
    const n = ready.shift();
    order.push(n);
    for (const e of EDGES) {
      if (e.from === n && targetSet.has(e.to)) {
        indeg[e.to] -= 1;
        if (indeg[e.to] === 0) {
          ready.push(e.to);
          ready.sort(byWave);
        }
      }
    }
  }
  return order;
}

// Re-evaluate affected items in topological dependency order.
export function reevaluate(starts, depth) {
  const roots = Array.isArray(starts) ? starts : [starts];
  const rootSet = new Set(roots.filter((id) => id in NODES));
  const valid = Object.fromEntries(Object.keys(NODES).map((id) => [id, true]));
  for (const r of rootSet) valid[r] = false;

  const affectedTargets = Object.keys(depth).filter((id) => !rootSet.has(id));
  const order = topologicalOrder(affectedTargets, depth);
  const results = {};

  for (const id of order) {
    const js = JUSTIFICATIONS[id] || [];
    const holding = js.findIndex((supports) => supports.every((s) => valid[s]));
    valid[id] = holding !== -1;
    const lost = [...new Set(js.flat().filter((s) => !valid[s]))].sort();
    results[id] = holding === -1
      ? { status: "invalid", lost, via: [] }
      : {
          status: "justified",
          via: [...js[holding]],
          lost,
          lostJustification: js.findIndex((s) => s.some((x) => !valid[x])),
        };
  }
  return { order, results };
}

// Pure deterministic entry point for single or repeat corrections.
export function applyCorrections(faultIds) {
  const input = Array.isArray(faultIds) ? faultIds : [faultIds];
  const corrected = [...new Set(input)].filter((id) => id in NODES).sort();
  const duplicateCount = input.filter((id) => id in NODES).length - corrected.length;
  const depth = traceCascade(corrected);
  const reeval = reevaluate(corrected, depth);
  const unreached = Object.keys(NODES).filter((id) => !(id in depth)).sort();
  const invalid = reeval.order.filter((id) => reeval.results[id].status === "invalid");
  const justified = reeval.order.filter((id) => reeval.results[id].status === "justified");
  return {
    corrected,
    duplicateCount,
    depth,
    order: reeval.order,
    results: reeval.results,
    invalid,
    justified,
    unreached,
  };
}

export const CASCADE = traceCascade(CORRECTION.target);
export const REEVAL = reevaluate(CORRECTION.target, CASCADE);
export const UNREACHED = Object.keys(NODES).filter((id) => !(id in CASCADE));

// Naive deletion: remove the memory. Nothing downstream is re-checked, so it all stays trusted.
export const NAIVE_STALE = Object.keys(CASCADE).filter((id) => id !== CORRECTION.target && REEVAL.results[id]?.status === "invalid");

export function actionsFor(faultIds) {
  const state = applyCorrections(faultIds);
  const hasM2 = state.corrected.includes("M2");
  const out = {
    X1: { tone: "invalid", text: "Hold order #4821 and pick a certified supplier" },
    D1: { tone: "invalid", text: "Withdraw “approved for medical parts” and the vendor ranking built on it" },
    X2: hasM2
      ? { tone: "invalid", text: "Remove Supplier A from the preferred list: speed backup also failed" }
      : { tone: "justified", text: "Keep Supplier A preferred, now on speed and price alone" },
    ask: hasM2
      ? { tone: "corrected", text: "Request renewed certificate and delivery SLA recovery plan" }
      : { tone: "corrected", text: "Ask Supplier A for a renewed certificate" },
    X3: { tone: "neutral", text: "Packaging order is untouched: it never relied on the corrected memories" },
  };
  return out;
}

export const LANES = [
  { key: "memory", label: "Memories", ids: ["M1", "M2", "M3"] },
  { key: "inference", label: "Inferences", ids: ["D1", "D2"] },
  { key: "decision", label: "Decisions", ids: ["X2", "X1", "X3"] },
];

export const ACTIONS = actionsFor([CORRECTION.target]);

// Deterministic relationship lookup for progressive detail views (mobile list / inspector).
// Accepts either a correction id array or an applyCorrections() result.
export function relationsFor(id, stateOrFaults) {
  const state = Array.isArray(stateOrFaults) || typeof stateOrFaults === "string"
    ? applyCorrections(stateOrFaults)
    : stateOrFaults;
  const isValid = (nid) => {
    if (state.corrected.includes(nid)) return false;
    const r = state.results[nid];
    return r ? r.status === "justified" : true;
  };
  const js = JUSTIFICATIONS[id] || [];
  const incoming = js.map((supports, index) => {
    const items = supports.map((from) => ({ id: from, valid: isValid(from) }));
    return { index, supports: items, holding: items.every((s) => s.valid) };
  });
  const outgoing = [...new Set(EDGES.filter((e) => e.from === id).map((e) => e.to))];
  return { incoming, outgoing };
}

export const STEP_SECONDS = 0.9; // one hop of the cascade animation
