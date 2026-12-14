# QAQC Handoff — `CA-V2-JUDGE` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-14 by the Architect (session model, `opencode-go/deepseek-v4.1-flash`)
> **Repo:** `C:\Git\Corpus Architect` (code baseline `7a568e3`, handoff `e2570d2`)
> **Working tree at issue:** DIRTY — 6 modified, 3 untracked (the coder's work; see §3)
> **Task:** the ADVISORY suitability judge (design option C), owner decisions D1/D3.
> **Coder dispatch:** GLM 5.3 via the Vibe CLI (`zai-glm-5-3`), bounded-write adapter.

---

## 1. Your role

You are **QAQC** (GPT-6 Luna; the coder was GLM 5.3 — different family). Verify
J1–J10 **independently**. Skepticism, not repair. Do not trust the coder's report:
re-derive every claim from the code and the suite. Write only under
`qa_qc/reports/`; no commits; never modify the task files; harvester READ-ONLY;
tests offline; all mutations on COPIES outside the repo.

---

## 2. Binding inputs

- Contract: `handoffs/CA-V2-JUDGE_coder_handoff.md` (J1–J10, §2 owner decisions).
- Coder report: `qa_qc/reports/CA-V2-JUDGE_iter1_coder.md` (read it, then verify).
- Design: `docs/DESIGN_CLI_WRAPPER_V2.md` §2 (option C + asymmetric verification).
- Schema: `schemas/attempt_record.schema.json` `suitability_review` (:114-157) + the
  `allOf` assessed coupling (:201-246). **The schema must be byte-identical to
  `7a568e3`** — this task must not touch it.
- Decisions of record: **D1** (5 samples, 3 train / 2 eval, fixed seed); **D3**
  (explicit judge endpoint only; unconfigured ⇒ no egress, record `assessed:false` +
  one `judge_error` aspect); **J1** (failure ⇒ `assessed:false`, null pair, exactly
  one `judge_error` aspect, record persists); **J2** (model id only); **J3**
  (`sampled` = qualified dataset ids).

---

## 3. Changed set at issue (verify it is EXACTLY this)

Modified: `corpus_architect/__init__.py` (0.5.0), `corpus_architect/cli.py`,
`corpus_architect/errors.py`, `corpus_architect/loop.py`, `pyproject.toml` (0.5.0),
`tests/test_cli_wrapper.py`. New: `corpus_architect/judge.py`,
`tests/test_judge.py`, `qa_qc/reports/CA-V2-JUDGE_iter1_coder.md`.

Anything else is scope drift. In particular `schemas/`, `docs/`, `tests/fixtures/`,
`README.md`, `LICENSE`, `.gitattributes`, `.gitignore`, `.github/`,
`qa_qc/cycle_log.md`, `corpus_architect/evaluate.py`, `corpus_architect/runner.py`,
`corpus_architect/configgen.py`, `corpus_architect/request.py` must be
byte-identical to `7a568e3`.

---

## 4. Mandatory battery (reproduce, do not quote)

```powershell
python -m pytest tests -q
python -m pyflakes corpus_architect tests
python -m corpus_architect --version
python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
git status --porcelain -uall
git -C "C:\Git\Dataset Harvester" status --porcelain
git diff 7a568e3 --numstat -- . ':!handoffs'
git diff 7a568e3 -- schemas docs tests/fixtures README.md LICENSE .gitattributes .gitignore .github qa_qc/cycle_log.md corpus_architect/evaluate.py corpus_architect/runner.py corpus_architect/configgen.py corpus_architect/request.py
```

Baseline claim: **279 passed** (201 prior + 78 new). Confirm the prior 201 are
still present and unweakened.

---

## 5. Criteria to verify (independent evidence required)

**J1 — config resolution.** `resolve_judge(None, env={})` → `None`; env-only;
file-only; per-key file-wins; unknown key / non-string → `JudgeConfigError`; a
partial config (model without base_url, and the reverse) → `JudgeConfigError`;
`api_key` may be `""`. **Probe the `{}` explicit-file case yourself** and rule on
the coder's deviation #5 (it raises rather than returning None).

**J2 — asymmetric verification.** Identical `(base_url.rstrip('/'), model)` pair
raises; different model on the same base_url passes; different base_url passes;
`judge=None` passes. Confirm `cli.main` calls it **before** `run_attempt` and that a
rejection exits 1 with no workspace and no harvester invocation. Note that the guard
is CLI-level only (a direct `run_attempt` caller bypasses it) — rule on whether
that is material against the handoff (which said "call it from cli.main").

**J3 — deterministic sampling.** 3 train + 2 eval on ample pools; `min` on short
pools with NO cross-split padding; same seed identical; different seed differs;
chosen rows are pool members; **recompute the sha256 rank independently** and
confirm the coder's pinned indices (train 4,5,1; eval 0,3 at seed 0 on its 6/4
fixture). Confirm `sampled_dataset_ids` is sorted-unique.

**J4 — prompt + strict parse.** `build_messages` carries `intent` and every
`criteria[].description`; a 5000-char field truncates to 1500; the prompt is
bounded. `parse_judgement` accepts a valid payload and ignores extra TOP-LEVEL
keys; rejects non-object, missing score, **bool score**, **NaN**, **+Inf**, **-Inf**,
out-of-range, empty/missing/non-list aspects, and malformed aspect fields. Note the
coder also rejects extra keys INSIDE an aspect (deviation #6) — rule on it.

**J5 — HTTP caller.** Code-review only (no socket): URL join, `Authorization` only
with a non-empty key, `Content-Type`, timeout, `choices[0].message.content`,
bounded errors. Confirm the offline suite never opens a connection (search the
tests for `urlopen`/`http`/`socket`; inject a sentinel if needed).

**J6 — review builder + J1 shape.** For EVERY `assessed:false` path (unconfigured,
zero rows, caller raises, caller returns garbage): `judge_model:null`, `score:null`,
`sampled:[]`, **exactly one** aspect named `judge_error`, non-empty evidence. For
success: `assessed:true`, `judge_model` == the model id ONLY (no `base_url`
substring), finite `score`, parsed aspects, sorted ids, `reviewed_at` set. Confirm
the caller is NEVER invoked when unconfigured or when there are zero rows.

**J7 — advisory only (the central invariant).** Build your own twin runs (not the
coder's tests): a passing attempt with a fake judge returning score 0.0 and a
below-gate attempt with a fake judge returning 1.0. Assert `accepted`,
`confidence`, `outcome`, `reason`, `criteria_results`, `approved_datasets` are
**byte-identical** to a judge-free run; only `suitability_review` differs. Confirm
`suitability_review` is placed after `verdict`, before `outcome`. Confirm the record
is serialized with `allow_nan=False` (grep the source; exercise the guard).

**J8 — schema untouched; records valid.** `schemas/` byte-identical. Every
persisted record — unconfigured, judge-failed, NaN-poisoned, judged-success —
validates under the schema + `validate_attempt_record`.

**J9 — battery + fences.** As §4. Version 0.5.0 in both literals; drift pin green;
CR=0 on every changed/new file; harvester clean; no new dependency (confirm
`judge.py` imports only stdlib + the existing `yaml`).

**J10 — falsification.** Re-run the four mutants yourself on copies, plus the
pristine-copy control: (a) flip `accepted` on `score < 0.5`; (b) rename the
`assessed:false` aspect or emit two; (c) invert the sampling rank; (d) `allow_nan=True`
with a poisoned NaN. Each must kill its intended test.

---

## 6. Adversarial probes (not in the coder's report — find real defects)

1. **Malformed `source_dataset` in a sampled row.** If the judge succeeds and the
   row's `source_dataset` violates the schema's `sampled` pattern (e.g. contains a
   space or no `/`), does `validate_attempt_record` raise `RecordError` and lose the
   record? Is that acceptable, or should `sampled_dataset_ids` filter to the
   qualified spelling? Rule on materiality.
2. **Stale splits on a re-used attempt dir.** If `attempt-N/` retains a previous
   run's `train.jsonl` and the new harvest fails with a package, does a configured
   judge sample stale rows? Trace `output_dir` and the harvester's write timing.
3. **Empty `{}` config** (deviation #5): is a loud partial-config error the right
   D3 reading, or should an explicitly empty file be treated as unconfigured?
4. **Broad `except Exception`** in `review_attempt`: it covers only the caller +
   parse. Could it swallow a real programming error and hide a defect? Is the
   advisory contract better served by this? Rule.
5. **`sampled` membership vs `approved_datasets`.** The judge samples the whole
   finalized package (the handoff permits this). Confirm the record never claims an
   id is approved when it is not, and that the schema's "same spelling" comment is
   not violated in meaning.
6. **`temperature: 0`** is an extra wire field (coder risk). Is it harmless on
   OpenAI-compatible endpoints, and is it within scope?
7. **Judge failure after harvest** must still persist a record (auditor carry from
   CA-V2-SCHEMA-OVERLAY finding 5). Confirm the J1 path skips schema-illegal shapes
   and does not raise at `validate_attempt_record`.

---

## 7. Verdict rules

PASS only if J1–J10 are independently evidenced, the advisory invariant holds on
YOUR twin runs, no fenced file changed, no test was weakened, and no material
defect survives §6. FAIL for: a verdict change, an out-of-scope edit, a weakened
test, a schema-legal record that is now rejected (or vice versa), a J1 path that
does not persist, non-deterministic sampling, or a real egress when unconfigured.
Non-material observations do not block; list them for the auditor.

---

## 8. Return contract

Write `qa_qc/reports/CA-V2-JUDGE_iter1_qa.md` (if the write tool is denied, use the
shell: UTF-8, no BOM, LF; or return the body in chat). End with:

```
=== HANDOFF RETURN ===
TASK: CA-V2-JUDGE — advisory suitability judge (option C)
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 7a568e3
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/CA-V2-JUDGE_iter1_qa.md | NONE (body in chat)
BATTERY:
  pytest:           PASS <n> passed | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS corpus-architect 0.5.0 | FAIL
  schemas-compile:  PASS | FAIL
  schema-fenced:    PASS byte-identical | FAIL
  harvester-untouched: PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  J1 .. J10         MET | UNMET — <one-line evidence each>
TWIN_RUNS:
  - passing attempt + score 0.0 — verdict byte-identical? <yes/no>
  - below-gate attempt + score 1.0 — routing byte-identical? <yes/no>
MUTATIONS:
  - (a) accepted flip — KILLED | SURVIVED
  - (b) J1 aspect rename/two — KILLED | SURVIVED
  - (c) inverted rank — KILLED | SURVIVED
  - (d) allow_nan=True + NaN — KILLED | SURVIVED
FINDINGS:
  1. [material|observation] <file:line> — <finding>
VERDICT: PASS | FAIL
=== END RETURN ===
```

Observed values only; a FAIL requires at least one material finding with a
reproduction.
