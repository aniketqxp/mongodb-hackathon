import React, { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import {
  NODES, EDGES, LANES, CORRECTIONS, CORRECTION, NAIVE_STALE, STEP_SECONDS, applyCorrections, actionsFor, relationsFor,
} from "./mechanism.js";

const W = 1160, H = 596, CW = 210, CH = 106;
const SHORT = {
  M1: "certification", M2: "3-day delivery", M3: "lowest quote",
  D1: "medical approval", D2: "vendor ranking",
  X1: "order #4821", X2: "preferred list", X3: "packaging order",
};
const MOBILE_MIN_SCALE = 0.66;

const STAGES = {
  recall: [
    { key: "before", label: "Before", next: "Apply correction" },
    { key: "correction", label: "Correction", next: "Trace dependencies" },
    { key: "cascade", label: "Cascade", next: "Re-evaluate" },
    { key: "reeval", label: "Re-evaluation", next: "Show result" },
    { key: "after", label: "After", next: "Start over" },
  ],
  naive: [
    { key: "before", label: "Before", next: "Delete the memory" },
    { key: "delete", label: "Delete", next: "Show aftermath" },
    { key: "aftermath", label: "Aftermath", next: "See how Recall handles it" },
  ],
};

const PILL = {
  trusted: "Trusted", corrected: "Corrected", affected: "Checking", invalid: "Invalidated",
  justified: "Still justified", unchanged: "Unchanged", stale: "Still trusted", deleted: "Deleted",
};

/* ---------- status logic: derived from the mechanism, per stage ---------- */

function nodeView(id, mode, stage, sim) {
  const d = sim.depth[id];
  if (mode === "naive") {
    if (id === CORRECTION.target && stage !== "before") return { status: "deleted" };
    if (stage === "aftermath" && NAIVE_STALE.includes(id)) return { status: "stale", delay: 0.25 + NAIVE_STALE.indexOf(id) * 0.35 };
    return { status: "trusted" };
  }
  if (sim.corrected.includes(id)) {
    const isInitial = id === CORRECTION.target;
    if (isInitial) return { status: stage === "before" ? "trusted" : "corrected" };
    return { status: stage === "after" ? "corrected" : "trusted" };
  }
  if (stage === "before" || stage === "correction") return { status: "trusted" };
  if (d === undefined) return { status: stage === "after" ? "unchanged" : "trusted", dim: stage !== "after" };
  if (stage === "cascade") return { status: "affected", delay: d * STEP_SECONDS };
  const r = sim.results[id];
  const delay = stage === "reeval" ? 0.4 + sim.order.indexOf(id) * 0.75 : 0;
  return { status: r.status, delay, prior: "affected" };
}

function edgeView(e, mode, stage, statuses, sim) {
  if (mode === "naive") {
    if (e.from === CORRECTION.target && stage !== "before") return { kind: "gone" };
    return { kind: "base" };
  }
  if (stage === "cascade" && e.from in sim.depth) return { kind: "pulse", delay: sim.depth[e.from] * STEP_SECONDS };
  if (stage === "reeval" || stage === "after") {
    const r = sim.results[e.to];
    if (r?.status === "justified" && r.via.includes(e.from)) {
      return { kind: "support", delay: stage === "reeval" ? 0.4 + sim.order.indexOf(e.to) * 0.75 : 0 };
    }
    const src = statuses[e.from];
    if (src === "invalid" || src === "corrected") return { kind: "broken" };
  }
  if (stage !== "before" && e.from === CORRECTION.target) return { kind: "broken" };
  return { kind: "base" };
}

/* ---------- small pieces ---------- */

function useDelayed(value, delaySec, reduced) {
  const [shown, setShown] = useState(value);
  useEffect(() => {
    if (!delaySec || reduced) { setShown(value); return; }
    const t = setTimeout(() => setShown(value), delaySec * 1000);
    return () => clearTimeout(t);
  }, [value, delaySec, reduced]);
  return shown;
}

function useNarrow(query = "(max-width: 779px)") {
  const [narrow, setNarrow] = useState(() => (typeof window !== "undefined" ? window.matchMedia(query).matches : false));
  useEffect(() => {
    if (typeof window === "undefined") return;
    const mq = window.matchMedia(query);
    const onChange = (ev) => setNarrow(ev.matches);
    setNarrow(mq.matches);
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, [query]);
  return narrow;
}

const KindIcon = ({ kind }) => {
  if (kind === "memory") return (
    <svg viewBox="0 0 16 16" aria-hidden><ellipse cx="8" cy="4" rx="5" ry="2" fill="none" stroke="currentColor" strokeWidth="1.4" /><path d="M3 4v8c0 1.1 2.2 2 5 2s5-.9 5-2V4M3 8c0 1.1 2.2 2 5 2s5-.9 5-2" fill="none" stroke="currentColor" strokeWidth="1.4" /></svg>);
  if (kind === "inference") return (
    <svg viewBox="0 0 16 16" aria-hidden><path d="M8 1.5l1.6 4.2 4.4.3-3.4 2.8 1.1 4.3L8 10.7l-3.7 2.4 1.1-4.3L2 6l4.4-.3z" fill="none" stroke="currentColor" strokeWidth="1.3" strokeLinejoin="round" /></svg>);
  return (<svg viewBox="0 0 16 16" aria-hidden><path d="M2 8h9M8 4.5L11.5 8 8 11.5" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" /><circle cx="13.5" cy="8" r="1.4" fill="currentColor" /></svg>);
};

const StatusGlyph = ({ status }) => {
  const p = { fill: "none", stroke: "currentColor", strokeWidth: 1.8, strokeLinecap: "round", strokeLinejoin: "round" };
  if (status === "invalid") return <svg viewBox="0 0 12 12" aria-hidden><path d="M3 3l6 6M9 3l-6 6" {...p} /></svg>;
  if (status === "justified" || status === "unchanged" || status === "trusted") return <svg viewBox="0 0 12 12" aria-hidden><path d="M2.5 6.3l2.3 2.2 4.7-5" {...p} /></svg>;
  if (status === "affected") return <svg viewBox="0 0 12 12" aria-hidden><circle cx="6" cy="6" r="4" {...p} strokeDasharray="2 2" /></svg>;
  if (status === "corrected") return <svg viewBox="0 0 12 12" aria-hidden><path d="M2 9.5l1-3 5-5 2 2-5 5z" {...p} strokeWidth="1.4" /></svg>;
  if (status === "stale") return <svg viewBox="0 0 12 12" aria-hidden><path d="M6 1.8L11 10.5H1z" {...p} strokeWidth="1.4" /><path d="M6 5v2.4" {...p} /></svg>;
  return null;
};

function subline(id, status, sim) {
  if (status === "corrected") return CORRECTIONS[id]?.shortNote || "Corrected";
  if (status === "affected") {
    const d = sim.depth[id];
    return `${d} ${d === 1 ? "step" : "steps"} from the correction`;
  }
  if (status === "invalid") return `Lost support: ${sim.results[id].lost.map((s) => SHORT[s]).join(", ")}`;
  if (status === "justified") return `Still rests on ${sim.results[id].via.map((s) => SHORT[s]).join(" + ")}`;
  if (status === "stale") return "Rests on a deleted memory";
  return NODES[id].note;
}

function NodeCard({ id, view, sim, hovered, onHover, reduced }) {
  const n = NODES[id];
  const status = useDelayed(view.status, view.delay, reduced);
  const shown = view.delay && status !== view.status ? (view.prior || status) : status;
  const deleted = shown === "deleted";
  return (
    <motion.div
      className={`node s-${shown} k-${n.kind}${view.dim ? " dim" : ""}${hovered ? " hovered" : ""}`}
      style={{ left: n.x, top: n.y, width: CW, height: CH }}
      onMouseEnter={() => onHover(id)} onMouseLeave={() => onHover(null)}
      onFocus={() => onHover(id)} onBlur={() => onHover(null)}
      tabIndex={0}
      aria-label={`${n.title}. ${PILL[shown]}.`}
      layout={false}
      animate={{ scale: shown === "affected" ? [1, 1.04, 1] : 1, opacity: view.dim ? 0.42 : 1 }}
      transition={{ duration: reduced ? 0 : 0.45 }}
    >
      {shown === "affected" && !reduced && <span className="ring" aria-hidden />}
      {shown === "corrected" && !reduced && <span className="ring violet" aria-hidden />}
      <motion.div className="node-body" animate={{ opacity: deleted ? 0 : 1, filter: deleted ? "blur(4px)" : "blur(0px)" }} transition={{ duration: reduced ? 0 : 0.7 }}>
        <div className="node-top">
          <span className="kind"><KindIcon kind={n.kind} /></span>
          <AnimatePresence mode="popLayout" initial={false}>
            <motion.span key={shown} className="pill" initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }} transition={{ duration: reduced ? 0 : 0.25 }}>
              <StatusGlyph status={shown} />{PILL[shown]}
            </motion.span>
          </AnimatePresence>
        </div>
        <div className="title">{n.title}</div>
        <div className="note">{subline(id, shown, sim)}</div>
      </motion.div>
      {deleted && <motion.div className="ghost" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: reduced ? 0 : 0.4 }}>Memory deleted</motion.div>}
    </motion.div>
  );
}

function pathFor(e) {
  const a = NODES[e.from], b = NODES[e.to];
  const x1 = a.x + CW, y1 = a.y + CH / 2, x2 = b.x, y2 = b.y + CH / 2;
  const mx = (x1 + x2) / 2;
  return `M${x1},${y1} C${mx},${y1} ${mx},${y2} ${x2 - 6},${y2}`;
}

function Edge({ e, view, focus, reduced, replayKey }) {
  const d = pathFor(e);
  const k = view.kind;
  const fade = focus === "out";
  return (
    <g className={`edge e-${k}${focus === "in" ? " focus" : ""}`} style={{ opacity: fade ? 0.18 : 1 }}>
      <motion.path d={d} className="edge-base" markerEnd={`url(#arrow-${k === "support" ? "support" : k === "broken" ? "broken" : focus === "in" ? "focus" : "base"})`}
        animate={{ opacity: k === "gone" ? 0 : k === "broken" ? 0.55 : 1 }} transition={{ duration: reduced ? 0 : 0.6 }} />
      {k === "pulse" && (
        <g key={`p-${replayKey}`}>
          <motion.path d={d} className="edge-trail" initial={{ pathLength: 0 }} animate={{ pathLength: 1 }}
            transition={{ delay: reduced ? 0 : view.delay + 0.1, duration: reduced ? 0 : STEP_SECONDS * 0.85, ease: "easeInOut" }} />
          {!reduced && (
            <motion.path d={d} className="edge-comet" initial={{ pathLength: 0.14, pathOffset: 0, opacity: 0 }}
              animate={{ pathOffset: 0.86, opacity: [0, 1, 1, 0] }}
              transition={{ delay: view.delay + 0.1, duration: STEP_SECONDS * 0.85, ease: "easeInOut" }} />
          )}
        </g>
      )}
      {k === "support" && (
        <motion.path key={`s-${replayKey}`} d={d} className="edge-support" initial={{ pathLength: reduced ? 1 : 0 }} animate={{ pathLength: 1 }}
          transition={{ delay: reduced ? 0 : view.delay, duration: reduced ? 0 : 0.7 }} />
      )}
    </g>
  );
}

/* ---------- narrow-screen progressive list view ---------- */

function MobileNodeRow({ id, view, sim, mode, stage, selected, connected, dimmed, edgeKinds, onToggle, onJump, reduced }) {
  const n = NODES[id];
  const status = useDelayed(view.status, view.delay, reduced);
  const shown = view.delay && status !== view.status ? (view.prior || status) : status;
  const deleted = shown === "deleted";
  const rel = relationsFor(id, sim);
  const hasIncoming = rel.incoming.length > 0;
  const hasOutgoing = rel.outgoing.length > 0;
  const showCorrectionTag = mode === "recall" && stage === "correction" && id === CORRECTION.target;

  const isSourceBroken = (fromId) => {
    if (mode === "naive") return fromId === CORRECTION.target && stage !== "before";
    return edgeKinds[`${fromId}-${id}`] === "broken";
  };

  return (
    <div
      id={`mnode-${id}`}
      className={`mnode s-${shown} k-${n.kind}${view.dim ? " dim" : ""}${selected ? " selected" : ""}${connected ? " connected" : ""}${dimmed ? " rel-dim" : ""}`}
    >
      <button
        type="button"
        className="mnode-btn"
        aria-expanded={selected}
        onClick={() => onToggle(id)}
      >
        <div className="node-top">
          <span className="kind"><KindIcon kind={n.kind} /></span>
          <span className="mnode-right">
            <span className="pill">
              <StatusGlyph status={shown} />{PILL[shown]}
            </span>
            <span className="mnode-chev" aria-hidden>{selected ? "−" : "+"}</span>
          </span>
        </div>
        <div className={`title${deleted ? " m-deleted-title" : ""}`}>{n.title}</div>
        <div className="note m-note">{deleted ? "Memory deleted — no record left of what relied on it" : subline(id, shown, sim)}</div>
        {(hasIncoming || hasOutgoing) && (
          <div className="mrel-summary">
            {hasIncoming && (
              <span className="mrel-line">
                <em>From:</em>{" "}
                {rel.incoming.map((g, gi) => (
                  <React.Fragment key={g.index}>
                    {gi > 0 && <strong className="mrel-or"> or </strong>}
                    {g.supports.map((s, si) => {
                      const ek = edgeKinds[`${s.id}-${id}`] || "base";
                      return (
                        <React.Fragment key={s.id}>
                          {si > 0 && " + "}
                          <span className={`mchip e-${ek}`}>{SHORT[s.id]}</span>
                        </React.Fragment>
                      );
                    })}
                  </React.Fragment>
                ))}
              </span>
            )}
            {hasOutgoing && (
              <span className="mrel-line">
                <em>Feeds:</em>{" "}
                {rel.outgoing.map((toId) => {
                  const ek = edgeKinds[`${id}-${toId}`] || "base";
                  return <span key={toId} className={`mchip e-${ek}`}>{SHORT[toId]}</span>;
                })}
              </span>
            )}
          </div>
        )}
      </button>

      {showCorrectionTag && (
        <div className="m-correction-tag">
          <StatusGlyph status="corrected" /> {CORRECTION.source}: {CORRECTION.badge}
        </div>
      )}

      {selected && (
        <div className="mnode-detail">
          {hasIncoming && (
            <div className="mdetail-block">
              <div className="mdetail-label">Depends on</div>
              <ul className="mdetail-list">
                {rel.incoming.map((g, gi) => {
                  const groupBroken = mode === "naive"
                    ? g.supports.some((s) => s.id === CORRECTION.target && stage !== "before")
                    : !g.holding && (stage === "reeval" || stage === "after");
                  const groupHold = mode === "recall" && g.holding && (stage === "reeval" || stage === "after");
                  return (
                    <li key={g.index} className={`mdetail-group${groupHold ? " hold" : groupBroken ? " lost" : ""}`}>
                      {rel.incoming.length > 1 && <span className="mpath-tag">Path {gi + 1}{groupHold ? " · holds" : groupBroken ? " · lost" : ""}</span>}
                      <div className="mjump-row">
                        {g.supports.map((s) => {
                          const broken = isSourceBroken(s.id);
                          return (
                            <button
                              key={s.id}
                              type="button"
                              className={`mjump${broken ? " broken" : groupHold ? " hold" : ""}`}
                              onClick={() => onJump(s.id)}
                            >
                              {SHORT[s.id]}
                            </button>
                          );
                        })}
                      </div>
                    </li>
                  );
                })}
              </ul>
            </div>
          )}
          {hasOutgoing && (
            <div className="mdetail-block">
              <div className="mdetail-label">Feeds into</div>
              <div className="mjump-row">
                {rel.outgoing.map((toId) => {
                  const ek = edgeKinds[`${id}-${toId}`] || "base";
                  return (
                    <button key={toId} type="button" className={`mjump e-${ek}`} onClick={() => onJump(toId)}>
                      → {SHORT[toId]}
                    </button>
                  );
                })}
              </div>
            </div>
          )}
          {!hasIncoming && !hasOutgoing && (
            <p className="mdetail-empty">Standalone item.</p>
          )}
        </div>
      )}
    </div>
  );
}

function MobileGraph({ mode, stage, sim, reduced }) {
  const [selected, setSelected] = useState(null);
  const views = Object.fromEntries(Object.keys(NODES).map((id) => [id, nodeView(id, mode, stage, sim)]));
  const statuses = Object.fromEntries(Object.entries(views).map(([id, v]) => [id, v.status]));
  const edgeKinds = Object.fromEntries(EDGES.map((e) => [e.id, edgeView(e, mode, stage, statuses, sim).kind]));

  const neighbors = useMemo(() => {
    if (!selected) return new Set();
    const set = new Set();
    for (const e of EDGES) {
      if (e.from === selected) set.add(e.to);
      if (e.to === selected) set.add(e.from);
    }
    return set;
  }, [selected]);

  const onToggle = useCallback((id) => setSelected((cur) => (cur === id ? null : id)), []);
  const onJump = useCallback((id) => {
    setSelected(id);
    const el = document.getElementById(`mnode-${id}`);
    el?.scrollIntoView({ behavior: reduced ? "auto" : "smooth", block: "nearest" });
  }, [reduced]);

  return (
    <div className="mgraph" aria-label="Dependency list">
      <p className="mgraph-hint">Tap any item to inspect its support paths and jump along links.</p>
      {LANES.map((lane) => (
        <section key={lane.key} className="mlane" aria-label={lane.label}>
          <div className="mlane-head">{lane.label}</div>
          <div className="mlane-list">
            {lane.ids.map((id) => (
              <MobileNodeRow
                key={`${id}-${mode}`}
                id={id}
                view={views[id]}
                sim={sim}
                mode={mode}
                stage={stage}
                selected={selected === id}
                connected={selected ? neighbors.has(id) : false}
                dimmed={selected ? selected !== id && !neighbors.has(id) : false}
                edgeKinds={edgeKinds}
                onToggle={onToggle}
                onJump={onJump}
                reduced={reduced}
              />
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}

/* ---------- graph canvas ---------- */

function Graph({ mode, stage, sim, reduced, replayKey, scrollable }) {
  const wrap = useRef(null);
  const [scale, setScale] = useState(1);
  const [hover, setHover] = useState(null);
  useLayoutEffect(() => {
    const ro = new ResizeObserver(([en]) => {
      const fit = en.contentRect.width / W;
      setScale(scrollable ? Math.max(MOBILE_MIN_SCALE, Math.min(1.15, fit)) : Math.min(1.15, fit));
    });
    ro.observe(wrap.current);
    return () => ro.disconnect();
  }, [scrollable]);

  const views = Object.fromEntries(Object.keys(NODES).map((id) => [id, nodeView(id, mode, stage, sim)]));
  const statuses = Object.fromEntries(Object.entries(views).map(([id, v]) => [id, v.status]));
  const focusOf = (e) => (!hover ? null : e.to === hover || e.from === hover ? "in" : "out");

  const canvas = (
    <div className="graph-wrap" ref={wrap} style={{ height: H * scale, minWidth: scrollable ? W * MOBILE_MIN_SCALE : undefined }}>
      <div className="graph" style={{ width: W, height: H, transform: `scale(${scale})` }}>
        <div className="lane" style={{ left: 14, width: 242 }}><span>Memories</span></div>
        <div className="lane" style={{ left: 314, width: 542 }}><span>Inferences</span></div>
        <div className="lane" style={{ left: 914, width: 242 }}><span>Decisions</span></div>
        <svg className="edges" width={W} height={H} viewBox={`0 0 ${W} ${H}`} aria-hidden>
          <defs>
            {[["base", "#AEB8C6"], ["focus", "#1B2333"], ["support", "#17855A"], ["broken", "#D0605C"]].map(([k, c]) => (
              <marker key={k} id={`arrow-${k}`} viewBox="0 0 10 10" refX="6" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
                <path d="M0,1 L8,5 L0,9 z" fill={c} />
              </marker>
            ))}
            <filter id="glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="3" /></filter>
          </defs>
          {EDGES.map((e) => (
            <Edge key={e.id} e={e} view={edgeView(e, mode, stage, statuses, sim)} focus={focusOf(e)} reduced={reduced} replayKey={`${replayKey}-${stage}`} />
          ))}
        </svg>
        {mode === "naive" && stage === "aftermath" && (
          <motion.div className="dangling" style={{ left: NODES.D1.x - 46, top: NODES.D1.y + CH / 2 - 14 }}
            initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: reduced ? 0 : 0.2 }}>?</motion.div>
        )}
        {Object.keys(NODES).map((id) => (
          <NodeCard key={`${id}-${mode}`} id={id} view={views[id]} sim={sim} hovered={hover === id} onHover={setHover} reduced={reduced} />
        ))}
        <AnimatePresence>
          {mode === "recall" && stage === "correction" && (
            <motion.div className="correction-tag" style={{ left: NODES.M1.x + 12, top: NODES.M1.y + CH + 12 }}
              initial={{ opacity: 0, y: 14, scale: 0.94 }} animate={{ opacity: 1, y: 0, scale: 1 }} exit={{ opacity: 0, y: -6 }}
              transition={{ duration: reduced ? 0 : 0.45, ease: [0.2, 0.8, 0.2, 1] }}>
              <StatusGlyph status="corrected" /> {CORRECTION.source}: {CORRECTION.badge}
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  );

  if (!scrollable) return canvas;
  return (
    <div className="graph-scroll-wrap">
      <p className="mgraph-hint">Swipe horizontally to pan the full three-column graph.</p>
      <div className="graph-scroll">{canvas}</div>
    </div>
  );
}

/* ---------- side panel ---------- */

function Panel({ mode, stage, sim, hasM2, repeatNote, onReapplyM1, onToggleM2, reduced }) {
  const fade = { initial: { opacity: 0, y: 8 }, animate: { opacity: 1, y: 0 }, exit: { opacity: 0, y: -4 }, transition: { duration: reduced ? 0 : 0.3 } };
  const reached = sim.order;
  const actions = actionsFor(sim.corrected);

  const content = {
    "recall-before": (
      <>
        <h2>An agent’s working memory</h2>
        <p>What it was told, what it inferred, and what it decided. Every arrow points from an item to what depends on it.</p>
        <p className="hint">Hover any item to see what it rests on.</p>
      </>
    ),
    "recall-correction": (
      <>
        <h2>A trusted memory is wrong</h2>
        <div className="correction-card">
          <div className="cc-source"><StatusGlyph status="corrected" />{CORRECTION.source}</div>
          <div className="cc-text">{CORRECTION.text}</div>
        </div>
        <p>Recall doesn’t delete the old memory. It marks it as corrected and keeps the reason, so anything built on it can still be traced.</p>
      </>
    ),
    "recall-cascade": (
      <>
        <h2>Following the dependencies</h2>
        <p>Recall walks every link out of the corrected memory.</p>
        <div className="stat-row">
          <div className="stat s-affected"><b>{reached.length}</b><span>potentially affected</span></div>
          <div className="stat"><b>{sim.unreached.length}</b><span>never reached</span></div>
        </div>
        <p className="hint">Nothing changes yet. These items are flagged for checking.</p>
      </>
    ),
    "recall-reeval": (
      <>
        <h2>Checking each one again</h2>
        <p>An item stays valid if any of its reasons still holds without the corrected memory.</p>
        <ul className="results">
          {sim.order.map((id, i) => (
            <motion.li key={id} className={`res s-${sim.results[id].status}`} initial={{ opacity: 0, x: 10 }} animate={{ opacity: 1, x: 0 }}
              transition={{ delay: reduced ? 0 : 0.4 + i * 0.75, duration: reduced ? 0 : 0.3 }}>
              <StatusGlyph status={sim.results[id].status} /><span>{NODES[id].title}</span>
            </motion.li>
          ))}
        </ul>
      </>
    ),
    "recall-after": (
      <>
        <h2>{hasM2 ? "Updated after repeat correction" : "Revised, with a paper trail"}</h2>
        <div className="stat-row three">
          <div className="stat s-invalid"><b>{sim.invalid.length}</b><span>invalidated</span></div>
          <div className="stat s-justified"><b>{sim.justified.length}</b><span>still justified</span></div>
          <div className="stat"><b>{sim.unreached.length}</b><span>untouched</span></div>
        </div>
        <h3>Proposed actions</h3>
        <ul className="actions">
          {Object.entries(actions).map(([k, a]) => (
            <li key={k} className={`act t-${a.tone}`}><span className="dot" />{a.text}</li>
          ))}
        </ul>
        <div className="repeat-box">
          <h3>Repeat correction check</h3>
          <div className="repeat-btns">
            <button type="button" className="mini-btn" onClick={onReapplyM1}>Re-apply M1</button>
            <button type="button" className={`mini-btn${hasM2 ? " on" : ""}`} onClick={onToggleM2}>
              {hasM2 ? "Clear 2nd fault (M2)" : "Apply 2nd fault (M2)"}
            </button>
          </div>
          {repeatNote && <p className="repeat-note" role="status">{repeatNote}</p>}
        </div>
      </>
    ),
    "naive-before": (
      <>
        <h2>Same memory, no Recall</h2>
        <p>This time the agent handles the correction the common way: by deleting the bad memory.</p>
      </>
    ),
    "naive-delete": (
      <>
        <h2>The memory is deleted</h2>
        <div className="correction-card muted">
          <div className="cc-source">{CORRECTION.source}</div>
          <div className="cc-text">{CORRECTION.text}</div>
        </div>
        <p>The wrong fact is gone. Nothing records that it was ever there, or what was built on it.</p>
      </>
    ),
    "naive-aftermath": (
      <>
        <h2>Its consequences stay</h2>
        <div className="stat-row">
          <div className="stat s-stale"><b>{NAIVE_STALE.length}</b><span>items still trusted</span></div>
        </div>
        <p>The approval, the ranking and order #4821 still stand. Their source has vanished, so there is nothing left to trace them back to.</p>
        <p className="warn">Order #4821 still goes to an uncertified supplier.</p>
      </>
    ),
  }[`${mode}-${stage}`];
  return (
    <aside className="panel" aria-live="polite">
      <AnimatePresence mode="wait">
        <motion.div key={`${mode}-${stage}`} {...fade}>{content}</motion.div>
      </AnimatePresence>
      <Legend mode={mode} />
    </aside>
  );
}

function Legend({ mode }) {
  const items = mode === "recall"
    ? ["trusted", "corrected", "affected", "invalid", "justified"]
    : ["trusted", "deleted", "stale"];
  const label = { ...PILL, affected: "Potentially affected" };
  return (
    <div className="legend">
      {items.map((s) => <span key={s} className={`lg s-${s}`}><i />{label[s]}</span>)}
    </div>
  );
}

function ExhibitIntro() {
  const [showImage, setShowImage] = useState(true);
  return (
    <section className="exhibit-intro" aria-labelledby="exhibit-title">
      <div className="exhibit-copy">
        <p className="exhibit-meta">MongoDB Agents in Context Toronto / Team hackathon project / 2026</p>
        <h1 id="exhibit-title">When an agent's memory is wrong, what else needs to change?</h1>
        <p className="exhibit-lede">Recall explored governed agent memory through a synthetic video feed. A parent could set a rule, inspect why a video appeared, and retract a memory, then see which recommendations depended on it.</p>
        <p>The team's idea: trace the consequences of a correction, preserve decisions with independent support, and leave a reason for what changed.</p>
        <div className="exhibit-links"><a href="#walkthrough">Explore the correction walkthrough <span aria-hidden="true">-&gt;</span></a><a href="#evidence">Read the evidence</a></div>
        <p className="exhibit-boundary">Portfolio exhibit / invented cases / browser only / no live model or database</p>
      </div>
      {showImage && <figure className="original-ui"><img src="./original-ui.png" alt="The original Governed Feed interface from the team hackathon project" onError={() => setShowImage(false)} /><figcaption>The original team interface, populated with synthetic fixtures for this capture. This is not a live or evaluated recommendation result.</figcaption></figure>}
    </section>
  );
}

function PortfolioBrief() {
  return (
    <section className="evidence" id="evidence" aria-labelledby="evidence-title">
      <div className="evidence-heading"><h2 id="evidence-title">Evidence, with boundaries</h2><p>Two kinds of work, separated by time and scope.</p></div>
      <div className="evidence-body">
        <article><h3>The team project</h3><p>At the MongoDB hackathon, Greatness, Aniket, David and Jasmine built the governed-memory concept together. Aniket worked on the core; David on the compiler and evaluation; Jasmine on the harness and UI; Greatness on data, mock, operations and Rust.</p><p>The original product used a synthetic video feed to demonstrate rules, explanations and memory retraction. The demo PIN was a confirmation device, not production authentication. An archived offline reference-rule scenario recalled and replayed two decisions, preserved one with independent support, and left six untouched. This is one invented scenario, not a deployment result.</p></article>
        <article><h3>Aniket's later individual work</h3><p>The supplier graph above is a separate, deterministic explanation of the same correction idea, not the original feed or a live run of the team system. Its checks cover a single correction, independent support, an untouched decision, re-applying the same correction and adding a second fault.</p><p>A later rank-effect evaluation used invented fixtures to distinguish an observed effect from a verified no-op. Its 19 tests completed with no failures or errors. In a read-only review of the archived offline evaluation, 3 of 8 suppress rows passed despite having no matching item in the baseline; all 6 prioritize rows had a match move up.</p></article>
        <article><h3>What the results do not prove</h3><p>Those 19 tests check the evaluator and selected planner/slate behavior; they are not a product accuracy score. The follow-on did not test the MongoDB engine, live model, database scoping or repeat behavior of the real retraction endpoint. The graph's repeat correction is a simulation, not a claim about that endpoint.</p></article>
      </div>
    </section>
  );
}

/* ---------- app ---------- */

export default function App() {
  const reduced = useReducedMotion();
  const narrow = useNarrow();
  const [mode, setMode] = useState("recall");
  const [mobileView, setMobileView] = useState("list");
  const [step, setStep] = useState(0);
  const [replay, setReplay] = useState(0);
  const [activeFaults, setActiveFaults] = useState([CORRECTION.target]);
  const [repeatNote, setRepeatNote] = useState("");

  const stages = STAGES[mode];
  const stage = stages[step].key;
  const sim = useMemo(() => applyCorrections(activeFaults), [activeFaults]);
  const hasM2 = sim.corrected.includes("M2");

  const reset = useCallback(() => {
    setStep(0);
    setActiveFaults([CORRECTION.target]);
    setRepeatNote("");
    setReplay((r) => r + 1);
  }, []);
  const switchMode = useCallback((m) => {
    setMode(m);
    setStep(0);
    setActiveFaults([CORRECTION.target]);
    setRepeatNote("");
    setReplay((r) => r + 1);
  }, []);
  const next = useCallback(() => {
    if (step < stages.length - 1) return setStep(step + 1);
    if (mode === "naive") { setMode("recall"); setStep(STAGES.recall.length - 1); return; }
    reset();
  }, [step, stages.length, mode, reset]);
  const back = useCallback(() => setStep((s) => Math.max(0, s - 1)), []);

  const reapplyM1 = useCallback(() => {
    const check = applyCorrections([...activeFaults, "M1"]);
    setActiveFaults(check.corrected);
    setRepeatNote("Idempotent: M1 is already tombstoned — cascade and results are unchanged.");
  }, [activeFaults]);

  const toggleM2 = useCallback(() => {
    if (hasM2) {
      setActiveFaults(["M1"]);
      setRepeatNote("Cleared M2: preferred list (X2) regains backup support via delivery + quote.");
    } else {
      setActiveFaults(["M1", "M2"]);
      setRepeatNote("Applied M2 (telemetry): preferred list (X2) lost its backup and is now invalidated; packaging (X3) stays untouched.");
    }
  }, [hasM2]);

  useEffect(() => {
    const onKey = (ev) => {
      if (ev.metaKey || ev.ctrlKey || ev.altKey) return;
      // a focused button already handles Space/Enter natively; arrows and R stay global
      if ((ev.key === " " || ev.key === "Enter") && ev.target.closest?.("button")) return;
      if (ev.key === "ArrowRight" || ev.key === " ") { ev.preventDefault(); next(); }
      else if (ev.key === "ArrowLeft") back();
      else if (ev.key.toLowerCase() === "r") reset();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [next, back, reset]);

  return (
    <div className="app">
      <ExhibitIntro />
      <div className="walkthrough-heading" id="walkthrough"><div><h2>Follow a correction</h2><p>Aniket's later individual simulation / invented supplier case</p></div><p>Step through a correction, compare deletion, then try a second fault.</p></div>
      <header className="top">
        <div className="brand">
          <svg viewBox="0 0 24 24" aria-hidden className="logo">
            <circle cx="5" cy="6" r="2.6" /><circle cx="5" cy="18" r="2.6" /><circle cx="19" cy="12" r="2.6" />
            <path d="M7.4 6.8 16.6 11M7.4 17.2 16.6 13" />
          </svg>
          <span>Recall</span>
        </div>
        <div className="seg" role="tablist" aria-label="Approach">
          {[["recall", "With Recall"], ["naive", "Naive deletion"]].map(([m, l]) => (
            <button key={m} role="tab" aria-selected={mode === m} className={mode === m ? "on" : ""} onClick={() => switchMode(m)}>
              {mode === m && <motion.span layoutId="seg" className="seg-bg" transition={{ duration: reduced ? 0 : 0.3 }} />}
              <span className="seg-l">{l}</span>
            </button>
          ))}
        </div>
        <button className="reset" onClick={reset}>
          <svg viewBox="0 0 16 16" aria-hidden><path d="M3 8a5 5 0 1 0 1.6-3.7M3 2.5v3h3" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" /></svg>
          Reset
        </button>
      </header>

      <main className="main">
        <section className="stage-card">
          {narrow && (
            <div className="view-switch" role="group" aria-label="Diagram view">
              <button type="button" aria-pressed={mobileView === "list"} className={mobileView === "list" ? "on" : ""} onClick={() => setMobileView("list")}>
                Dependency list
              </button>
              <button type="button" aria-pressed={mobileView === "graph"} className={mobileView === "graph" ? "on" : ""} onClick={() => setMobileView("graph")}>
                Full graph
              </button>
            </div>
          )}
          {narrow && mobileView === "list" ? (
            <MobileGraph mode={mode} stage={stage} sim={sim} reduced={reduced} />
          ) : (
            <Graph mode={mode} stage={stage} sim={sim} reduced={reduced} replayKey={replay} scrollable={narrow} />
          )}
          <nav className="stepper" aria-label="Walkthrough">
            <ol>
              {stages.map((s, i) => (
                <li key={s.key} className={i === step ? "cur" : i < step ? "done" : ""}>
                  <button onClick={() => setStep(i)} aria-current={i === step ? "step" : undefined}>
                    <span className="num">{i + 1}</span>{s.label}
                  </button>
                </li>
              ))}
            </ol>
            <div className="nav-btns">
              <button className="ghost-btn" onClick={back} disabled={step === 0}>Back</button>
              <button className="primary" onClick={next}>{stages[step].next}</button>
            </div>
          </nav>
        </section>
        <Panel
          mode={mode}
          stage={stage}
          sim={sim}
          hasM2={hasM2}
          repeatNote={repeatNote}
          onReapplyM1={reapplyM1}
          onToggleM2={toggleM2}
          reduced={reduced}
        />
      </main>

      <PortfolioBrief />

      <footer className="foot">Simulated concept prototype. All data is synthetic; nothing here talks to a database or a model.
        <span className="keys">← → to step, R to reset</span>
      </footer>
    </div>
  );
}
