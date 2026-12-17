# Corpus Architect — contract

**Status:** design. This document states what the layer is and where its
boundaries are. It is the canonical description; the harvester's copy
(`docs/INTERIM_TASK_ARCHITECT_CONTRACT.md`) is now historical and points here.

Last revised: 2026-12-11.

---

## 1. Purpose

A project architect states a **need** — "this cluster needs specialists in
technical documentation", or "we need more Python code at this shape". Nothing
today turns that need into a concrete harvestable request, and nothing judges
what comes back.

The Corpus Architect does both:

1. interpret the requirement;
2. build a **harvest handoff** the Dataset Harvester accepts;
3. declare the **QAQC protocol** before data arrives;
4. invoke the harvester, then judge what it returned;
5. **audit** — accept, refine the category, or request more;
6. repeat until met, exhausted, or the attempt cap is reached;
7. route the outcomes: good sets downstream, unused sets to a categorised
   archive, everything to a lessons-learned record.

## 2. Topology

```
Project Architect (agent)
      │  requirement + handoff
      ▼
Corpus Architect (agent, this repo)      intelligence: plans, judges, routes
      │  harvest handoff
      │  QAQC protocol
      ▼
Harvester (agent, invoked by this layer)  mechanical: gathers, reports
      ▲
      └──── returns datasets + provenance + mechanical facts → verdict → route
```

- The project architect is an agent that invokes this layer.
- This layer is an agent that invokes the harvester.
- The harvester's **handoff contract lives in the harvester agent's
  instructions**; this layer calls it with a conforming request. See
  `docs/HARVEST_HANDOFF.md`.

## 3. Division of judgement

This is the load-bearing rule of the design.

| Concern | Owned by | Evidence |
|---|---|---|
| Licence permitted | **Harvester** | allowlist + decision ledger |
| Split integrity, no train/eval leak | **Harvester** | `content_index` ownership |
| Provenance pinned and truthful | **Harvester** | sidecar + export gate |
| Format readable, rows parse | **Harvester** | statuses + `schema_json` |
| Is it relevant to the need? | **Corpus Architect** | QAQC protocol |
| Is the quality sufficient? | **Corpus Architect** | QAQC protocol |
| Is there enough of it? | **Corpus Architect** | yield measurement |
| Is this the right category at all? | **Corpus Architect** | category selection |

**The harvester never judges suitability; this layer never overrides a
mechanical failure.** This layer may only add *stricter* checks — it cannot
accept data the harvester refused to export.

## 4. Responsibilities in order

### 4.1 Interpret
Identify the domain, expected data shape (code / QA / prose / tabular), quality
bar, and stopping conditions (target volume, attempt cap).

### 4.2 Plan
Produce a harvest handoff conforming to `docs/HARVEST_HANDOFF.md`: request
identity, category shape, sources allowed, limits, licence policy, and the
acceptance expectation in terms the QAQC protocol can test.

### 4.3 Declare QAQC
State, **before** harvesting, how returned data will be judged — the mechanical
checks the harvester already enforces (so they are not re-litigated) plus the
suitability checks only this layer can make. The protocol is recorded with the
request.

### 4.4 Invoke and judge
Call the harvester, receive the package, run the protocol. **The verdict is
recorded against the request** — this is the point the owner called out: the
decision on whether data is good is stored, not implicit.

### 4.5 Audit and iterate
On the verdict: **accept**, **refine** (narrower query, different source, tighter
shape), or **request more** (same category, deeper). Repeat until met,
source-exhausted (the harvester reports it plainly), or the attempt cap is hit.
Every iteration's request, verdict and outcome is retained.

On exhaustion a request may escalate to the **Dataset Generator** — a separate
project — to propose a corpus for a domain that has none. This layer owns the
admission decision on generated data exactly as it owns QAQC on harvested data.

### 4.6 Route
- **good sets** → downstream (training);
- **unused / processed sets** → a categorised archive for future use;
- **everything** → a lessons-learned record.

## 5. What exists to build on

The harvester already provides the fan-out this layer needs:

| Capability | Surface |
|---|---|
| One category per call | `--category NAME` |
| Config | `--config categories.yaml` |
| Pinned Kaggle reads | `--kaggle-config PATH` |
| Discovery filtering (opt-in) | `--discovery-config PATH` |
| Parallelism / timeout | `--workers N`, `--timeout SECONDS` |
| Export gate | `--export-check` |
| Duplicate profile | `--duplicate-report PATH` |
| Corrective levers | `--recover`, `--retire-source`, `--defer-source` |
| Return surface | `harvest_manifest.json`, staging tree, `*.provenance.json`, export report |

## 6. Mechanisms this layer must build

1. **Request identity and persistence** — one record per request: the ask, the
   handoff, the QAQC protocol, each returned package, each verdict.
2. **Verdict write-back** — the suitability decision stored against the request.
3. **Lessons-learned capture** — a structured record of each loop.
4. **Archive categorisation** — an organising scheme over "processed" data (by
   domain, reason for non-use, source).
5. **Harvester invocation** — v1 drives the harvester CLI (see §7).

## 7. Decision: the harvester is driven via its CLI (v1)

The harvester's first-class request entry point does not exist. Rather than
design against a guess, v1 **wraps the existing CLI**: translate a handoff into
generated config files and invoke the harvester, reusing the tested path
(discovery, dedup, split integrity, provenance, export gate).

**Promote later** — once the handoff schema here is settled and in use, a
first-class `harvest --request request.json` entry point can be added to the
harvester, and this layer can key verdicts to it directly.

## 8. Invariants

- **Mechanical failures are not negotiable.** Mis-licensed, split-leaking, or
  unpinned data cannot be accepted here.
- **Idempotency is exploitable.** Re-issuing the same request against the same
  versions must not duplicate rows; retries are free.
- **Every decision is attributable.** Accept / refine / reject records who or
  what decided, and why.
- **Effort is bounded.** Every loop has an attempt cap and a source-exhaustion
  stop.

## 9. Open questions

1. **Canonical handoff schema** — this repo owns it (see
   `docs/HARVEST_HANDOFF.md`); confirm the field set. **RESOLVED 2026-12-10:**
   drafted and validated at `schemas/harvest_request.schema.json`.
2. **Where request state lives** — **RESOLVED 2026-12-10 (owner): state lives
   here, not in the harvester.** See §9a.
3. **What "good enough" means numerically** per requirement (rows, coverage,
   pass rate), and who sets it. **PARTLY RESOLVED 2026-12-10 (owner):** a
   confidence gate of **≥ 75%** before passing a dataset to the primary
   architect; see §9b. What "75%" measures remains open.
   **RESOLVED 2026-12-11 (owner):** confidence = the fraction of the project
   architect's **declared criteria satisfied**, deterministic criteria first.
   The decision is recorded in §9d.
4. **Archive re-admission** — how archived unused sets return, under what
   identity.
5. **Lessons-learned feedback** — does it inform future category selection, or
   is it reference only?
6. **Prose verification** — entirely here (a QAQC concern), or partly in the
   harvester as mechanical format checks?

### 9a. State ownership (decided 2026-12-10)

**The harvester knows only that it received a request, and forgets it once the
Corpus Architect clears the work** (accepted / removed / otherwise closed). All
request state — the ask, the handoff, the QAQC protocol, the returned package,
the verdict, the outcome — lives **here**.

What that means concretely:

| Concern | Owner | Lifetime |
|---|---|---|
| Request identity, intent, handoff | **Corpus Architect** | permanent |
| QAQC protocol + verdict + outcome | **Corpus Architect** | permanent |
| Returned package (manifest, staging, provenance) | **Corpus Architect** (referenced by path) | permanent |
| "A request was received and is open" | **Harvester** | until cleared |
| Per-dataset harvest status (for `needs_harvest`) | **Harvester** | permanent |

**The subtlety, stated plainly:** the harvester's acquisition state is *not*
request state and does not become it. `harvested_datasets` is keyed
`(dataset_id, category)` and drives `needs_harvest` from `(sha, last_modified,
status, next_eligible_at)` — it answers "should I attempt this dataset again?",
never "was this approved?". Those are different questions with different
lifetimes, and conflating them is what would create two sources of truth.

So the harvester keeps a **request tombstone** (open request ids) and nothing
else about the request; it cannot answer "why was this harvested" — nor should
it. That answer is a Corpus Architect verdict. DBF-G2-LIFECYCLE: the
harvester's tombstone is a **per-attempt local marker** (each attempt has its
own state DB); the authoritative request-level status is owned by the Corpus
Architect (`request_status.json` plus the per-attempt seals).

**Consequence to design for:** because the harvester forgets a cleared request,
the Corpus Architect's record is the *only* durable link between a request and
its data. Anything that must survive a request being cleared — approvals,
re-admission candidates, the Historian's inputs — must be recorded here, not
inferred from the harvester later.

### 9b. The confidence gate (decided 2026-12-10)

**Owner rule:** the Corpus Architect passes a dataset to the **primary
(project) architect** when it sees **confidence ≥ 75%**. The project architect
then decides **submit** or **return for archival**.

```
Corpus Architect   confidence >= 75%   ->  pass to primary architect
                                            ├─ submit -> corpus / approved
                                            └─ return -> archival
                   confidence <  75%   ->  below threshold: refine or request more
```

**What "75%" measures is still open**, and it governs whether the gate is real.
*(Superseded 2026-12-11 — resolved, see the decision below and §9d. This marker
extends over the sentence that follows **and the table it introduces**: "No
confidence figure exists anywhere in the chain today" was true as of
2026-12-10; since CA-SCHEMA-1 the attempt record's verdict carries
`confidence`. The table describes that superseded 2026-12-10 landscape.)*
No confidence figure exists anywhere in the chain today:

| Source | What it offers | Can it yield 75%? |
|---|---|---|
| LLM schema verdict | `{accept: bool, reason: str}` — **binary, no score** | Not as-is |
| Harvester per-dataset counters | `records_saved`, `quarantined`, `duplicates_skipped`, `rows_scanned`, `status` | Not directly — evidence, not judgement |
| Export gate | allowed / review / blocked | No |

**Direction (owner, 2026-12-10): the confidence measure is derived from criteria
the project architect supplies with the requirement** — e.g. "a Python library
with emphasis on certain coding tasks" — and those criteria likely require a
**test suite**. §9c records what that implies.

**Decision (owner, 2026-12-11): the gate now has its measure.** confidence =
**fraction of the project architect's declared criteria satisfied**, with
deterministic (manifest-derived) criteria evaluated first. Recorded in §9d;
schemas and protocol updated under task CA-SCHEMA-1.

### 9c. Criteria and the test-suite gap (2026-12-10)

The project architect states acceptance criteria with the requirement. That is a
better foundation than any of the three measures above, because criteria are
*checkable* rather than self-reported. But it exposes a real gap:

**The harvester carries `unit_tests` on every record and never executes them.**
Verified: `normalize_row` populates `"unit_tests": tests` (`gh:2705`); the field is
part of the record schema and is exported. The python verifier
(`_freshness_python_ast`) checks only for **deprecated symbols** — nothing runs
the tests.

Where `unit_tests` does and does not participate, stated precisely (verified):

| Use | Includes `unit_tests`? |
|---|---|
| Record schema / staging / export | **Yes** — carried verbatim |
| Export-surface identity (`_record_surface_sha`, every field) | **Yes** |
| Dedup content key (`_record_content_sha`, `full_code` only) | **No** |

So two rows with identical code but different tests are treated as the **same
content** for deduplication, yet distinguished at export. `unit_tests` is
payload, not evidence — nothing scores it.

Implication for the confidence gate: **criteria whose satisfaction requires
executing tests cannot be scored today at either layer.**

Two ways forward, and the choice matters:

1. **Score criteria the harvester can already prove** — record health, split
   integrity, licence certainty, duplicate ratio, schema acceptance. Deterministic
   and available now, but it cannot express "emphasises certain coding tasks".
2. **Make test execution a real verifier** — execute `unit_tests` against
   `full_code` and use the pass rate as the measure. This is what would make a
   project architect's criteria meaningful for code specialists, and `unit_tests`
   is already carried end to end, so the data is there.

A criterion like "emphasises certain coding tasks" additionally needs a
**task-shape filter** — the harvester's opt-in discovery filter already carries
`modals`/`tasks` and could be extended, but "coding tasks" is a semantic
judgement, which per §3 belongs to this layer.

**Recommendation:** treat the criteria as the acceptance definition (they are),
and define the confidence as *fraction of declared criteria satisfied*. For code
specialists that means option 2 is on the critical path — without executed tests,
"confidence" would be a proxy for data health, not fitness.

**Decision (owner, 2026-12-11): option 2 adopted.** Test execution becomes a
real **harvester verifier** — deterministic, with **sandboxing as a design
requirement** — queued as harvester task **EXEC-1**; it is not built in this
repo. **Criteria selection and pass-rate interpretation stay with the Corpus
Architect.** Until EXEC-1 lands, a `min_test_pass_rate` criterion is reported
`satisfied: false` with evidence naming the unavailable verifier — it must never
silently pass (`docs/HARVEST_HANDOFF.md` §4.1).

### 9d. Owner decisions — confidence measure, test execution, verdict granularity (2026-12-11)

Owner decisions of 2026-12-11, as recorded in the harvester's
`qa_qc/cycle_log.md` ("OWNER DECISION — the two §8.1 blockers resolved").
Implemented in the schemas under task CA-SCHEMA-1.

1. **Confidence measure.** confidence = **fraction of the project architect's
   declared criteria satisfied**; deterministic (manifest-derived) criteria
   first. The owner's **≥ 0.75 gate** (§9b) stands: at confidence ≥ 0.75 the
   Corpus Architect passes the dataset(s) to the primary architect — outcome
   `pass-to-architect` — who decides **submit** or **return-for-archival**;
   below, refine or request more. The gate is an owner rule, **not** a tunable:
   there is no per-request threshold field.
2. **Test-execution placement.** Executing `unit_tests` is a **harvester
   verifier** (deterministic) with **sandboxing as a design requirement**
   (queued as EXEC-1, §9c). Criteria selection and pass-rate interpretation
   stay with the Corpus Architect.
3. **Verdict granularity.** The verdict records **per-dataset approvals**
   (`verdict.approved_datasets`), provider-qualified ids in the harvester's
   `qualified_dataset_key` spelling: HF ids raw `org/name`, other providers
   `<provider>:org/name`. This closes the Dataset Historian's "one cheap
   step": approvals are read from the stored verdict, not re-derived from
   harvester state (which, per §9a, cannot answer "was this approved?").

Schema surface: `criteria` (required array, four closed check shapes) in
`schemas/harvest_request.schema.json`; `confidence`, `criteria_results`,
`approved_datasets` (required in the verdict), the `pass-to-architect` outcome,
and the optional `architect_decision` in `schemas/attempt_record.schema.json`.
The evaluation protocol and the cross-field rules JSON Schema cannot express
are documented in `docs/HARVEST_HANDOFF.md` §4.1 and pinned by
`tests/test_schemas.py`.

## 10. Known constraints from the harvester's live runs

Recorded so this layer plans around them rather than rediscovering them:

- **Schema verdicts are not reproducible on borderline content** and are biased
  by the dataset name (measured 2026-12-08). A single verdict on borderline data
  is provisional; re-runs are not comparable. The QAQC protocol must allow for
  this — e.g. tiered acceptance or repeated verdicts.
- **The model is slow** (~35–60 s per schema call; the 31B emits reasoning).
  The harvester's `--timeout` default of 60 s is too tight; use 600.
- **Kaggle has no streaming API** — a pinned file downloads whole, so file size
  is a real cost. Zenodo permits files up to 50 GB.
- **Discovery is now metadata-aware** (opt-in filter), so a handoff can ask for
  modality/size constraints rather than relying on query wording alone.
