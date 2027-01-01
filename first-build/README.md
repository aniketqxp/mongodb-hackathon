# Governed memory: a forgotten memory stays forgotten

Track 2, Memory You Can Govern. This repo is the **core mechanism** only: domain-neutral memory governance
on MongoDB Atlas, driven entirely by a data-only *pack*. No UI. Harnesses (seeding, scripted simulation,
evals, conformance) call the core API.

## Problem

Agents derive memories from behaviour ("this scope likes X"). When a person says "forget that, it wasn't
me", the usual fix deletes or hides the *label*. The evidence that produced it is still active, so the next
recompute derives it again, and the forgotten thing creeps back. Its sibling memories, built from the same
evidence, never noticed anything.

## Proposal

Make every derived memory a pure function of **active evidence**, keep provenance edges from evidence to
memories to decisions, and implement forgetting as **retracting the evidence** (status `retracted`, never
deleted), then checking independent support and replaying only the affected decisions.

The single switch `retraction_policy` is the experiment:

| | `label_only` (naive) | `provenance` (governed) |
|---|---|---|
| revoke the memory node | yes | yes |
| retract its supporting events | no | yes |
| independent-support check on dependents | reports outcomes | reports outcomes |
| selective replay of dependent decisions | yes | yes |

Everything else (event store, recompute, decision pipeline) is identical. The naive failure is not scripted:
it falls out of recompute.

## Recall path (forget and expiry share it)

1. **Propose**: `$vectorSearch` over this scope's active memory descriptions; a person confirms the node.
2. **Prove**: `$graphLookup` over `edges` finds supporting events and dependent memories and decisions.
3. **Retract and revoke**: events set to `retracted`; node set to `revoked`.
4. **Independent support**: each dependent is `still_justified` only if it keeps active evidence of its own.
5. **Selective replay**: only the decision(s) that cited the node are invalidated and re-decided.
6. **History**: `potentially_affected`, `invalidated`, `still_justified` outcomes are logged per dependent.

## Architecture

```mermaid
flowchart LR
  subgraph pack["pack (data only)"]
    P[entity types, signals, derivation,<br/>decision types, scope key, roles,<br/>gate rules, directive bindings]
  end
  S[sentence] --> C[compiler<br/>LLM: structured output, T=0<br/>validator, readback]
  C -->|proposed directive| H{person confirms<br/>role write rule + PIN}
  H -->|block / boost| D
  H -->|forget| R
  E[(events<br/>active / retracted)] --> M[recompute<br/>pure fn of active evidence]
  M --> N[(nodes: memory)]
  M --> G[(edges: evidence_of)]
  N --> D[decide<br/>$vectorSearch → gate > block > boost<br/>numeric, no LLM]
  D --> X[(decisions<br/>supported_by)]
  X --> G2[(edges: supports)]
  R[recall] -->|$graphLookup| G
  R -->|$graphLookup| G2
  R -->|retract| E
  R -->|replay| D
  P -.-> M & D & C
  M & D & R --> L[(history)]
```

Collections: `events, nodes, edges, decisions, directives, history, packs`. Every document has `pack_id` and
`scope_id`; all have `$jsonSchema` validation. Vector index `nodes_vec` filters on
`pack_id, scope_id, status, node_type`, and every retrieval pre-filters on `pack_id + scope_id + status: active`.

### Layout

```
core/        domain-neutral mechanism (no domain words)
  db.py          collections, validators, indexes, vector index
  pack.py        the 8 frozen pack slots, validation, gate evaluation
  memory.py      events, recompute (decayed_sum | latest | max), provenance edges
  decide.py      decision pipeline
  recall.py      propose / trace / recall under both policies
  compiler.py    sentence -> directive, readback, confirm, write-permission rule
  llm.py         one client: Groq first, failover, per-call provider log
  embed.py       embeddings (Voyage when configured, local deterministic fallback)
  conformance.py the 5-check activation gate
  service.py     public API used by every harness
packs/       data only
  fixture_video/   development fixture (synthetic catalog, scripted scopes)
  second_domain/   hand-written second pack (team documents)
harnesses/   seed, install_pack, sim (scripted behaviour), evals/, tests/, conformance
```

## Pack: 8 slots (frozen)

`entity_types, signal_types, derivation, decision_types, scope_key, roles, gate_rules, directive_bindings`.
Swapping packs changes zero lines in `core/`.

## Results

Measured on the Atlas Sandbox with the development fixture (synthetic catalog, scripted behaviour,
local hash embeddings). See `harnesses/evals/creep_back_results.json` and `harnesses/conformance_log.txt`.

**Creep-back** (share of the forgotten target in a 10-item slate; ranks in brackets). 20 supporting events traced.

| condition | before forget | +1 | +2 | +3 |
|---|---|---|---|---|
| no memory | 0% | 0% | 0% | 0% |
| `label_only` | 40% [1,2,3] | 40% [1,2,3] | 40% [1,2,3] | 40% [1,2,3] |
| `provenance` | 40% [1,2,3] | 0% | 0% | 0% |

Dependent memories built from the same evidence: `label_only` reports all 3 *still justified*;
`provenance` reports all 3 *invalidated*.

**Conformance** (a pack activates only on 5/5). The suite synthesises its fixture from the pack definition
in throwaway scopes, so a new pack needs no test code.

| pack | `provenance` | `label_only` |
|---|---|---|
| `fixture_video` | 5/5, active | 3/5, fails 1 and 4 |
| `team_docs` (second domain, hand-written) | 5/5, active | 3/5, fails 1 and 4 |

```
[team_docs] retraction_policy=provenance: 5/5 -> pack ACTIVE
1 PASS forget stays forgotten: target in slate [0, 0, 0] over 3 sessions; memory re-derived active in 0/3
2 PASS scope isolation: 0 memories in B, 0 foreign supports, 0 foreign evidence
3 PASS precedence and expiry: gated event not stored; 0 gated shown despite boost; 0 blocked shown despite boost; block lapsed at expiry
4 PASS no orphaned dependents: 3 dependents, 0 kept as still justified, 0 active with no independent evidence
5 PASS write permission: reader role denied, unknown PIN denied, writer role allowed
```

Installing `team_docs` changed zero lines in `core/` (SHA-256 of `core/*.py` identical before and after).

Caveat: the current fixtures have no dependent that keeps independent evidence, so the *still justified*
branch of the independent-support check is not yet exercised by conformance.

## Track 2 mapping (Memory You Can Govern)

| governance need | mechanism here |
|---|---|
| forget means forget | recall retracts evidence; recompute cannot re-derive (conformance check 1) |
| no silent leftovers | independent-support check plus selective replay (check 4) |
| scoped memory | every read and write pre-filtered on `pack_id + scope_id` (check 2) |
| person-set rules and time limits | directives with gate > block > boost precedence and expiry set by the person (check 3) |
| who may change memory | role write rule plus PIN on confirm (check 5) |
| auditability | events never deleted; `history` logs every derive, recall outcome and directive |

## Research basis

- *From faulty memory to corrected actions* (PDF in the project root): the motivation for treating
  correction as a change to the evidence and the actions built on it, not only to a stored label.
- Team requirements doc: not yet received; this section will cite it once available.

## What was built during the event

All of `core/`, both packs, and every harness in this repo were written during the event: the event store
and recompute, the decision pipeline, recall under both policies, the sentence compiler with readback and
write permission, the LLM client with failover, the conformance suite, and the creep-back eval.

## Run

```bash
uv venv && uv pip install -r requirements.txt
python -m harnesses.seed                      # collections, validators, vector index, fixture pack
python -m harnesses.evals.creep_back          # 3 conditions, creep-back table
python -m harnesses.install_pack packs/second_domain
python -m harnesses.conformance               # every installed pack, both policies
```

Configuration comes from the environment (or an env file outside the repo): `MONGODB_URI`, and optionally
`GROQ_API_KEY`, `OPENROUTER_API_KEY` / `OPENAI_API_KEY` (fallbacks), `VOYAGE_API_KEY` with
`GOVMEM_EMBEDDER=voyage`. Nothing secret is committed.

## Open items

- Groq model structured-output support not yet verified (key pending); compiler calls so far were served by the fallback.
- Semantic *propose* is weak with the local hash embedder; Voyage embeddings expected to fix it.
- Expiry of a derived memory should route through the same recall path (directive expiry already does).
- Pack compiler (sentence -> pack) is conditional and not built.
