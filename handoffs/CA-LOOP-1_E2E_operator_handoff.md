# Operator Handoff — `CA-LOOP-1 LIVE E2E` (post-commit, owner-reviewed)

> **Issued:** 2026-12-12 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repos:** `C:\Git\Corpus Architect` (CA, the wrapper) driving
> `C:\Git\Dataset Harvester` (HV, the harvester) — both on `main`, pushed.
> **Authority:** owner direction 2026-12-12 (live end-to-end validation);
> EXEC-1B residual-risk acceptance + pilot-first rail (harvester cycle log);
> F6 private/internal acceptance of the Codeforces family.
> **Executor:** the owner, or the architect authorized by the owner. **Scratch
> only — no production opt-in until this run is reviewed.**

---

## 1. Purpose

Prove the WHOLE chain on real data: CA wrapper `run` → validate + full-match the
request → generate config → open tombstone → real harvest (with the `io_exec`
executor running real Codeforces programs) → export-check → measure → evaluate
the four criteria → confidence → verdict → routing → schema-valid attempt record
→ clear tombstone. This is the first live run through the intelligence layer.

## 2. Preconditions (check in order)

1. **The model server is up, launched with the ALIAS** (not the GGUF direct
   path — the pilot's preflight FAIL was that launch artifact). Verify in the
   HV repo:
   ```powershell
   cd "C:\Git\Dataset Harvester"
   python live/preflight.py --config live/pilot_exec1b_categories.yaml --chat
   ```
   Must print `PREFLIGHT: PASS`. If the model name FAILs, the server was launched
   by path — restart it with the alias `unsloth/gemma-4-31B-it-GGUF:Q4_K_XL`.
2. Network to huggingface.co; `datasets` installed; ≥2 GB free disk.
3. Both repos on `main` (CA `64184e3`+, HV `bce6e46`+); `python -m corpus_architect
   --help` works in the CA repo.
4. **Fence check:** the run writes ONLY under `CA/attempts/REQ-2026-12-12-001/`
   (gitignored scratch). It never touches a production harvester tree.

## 3. The command (from the CA repo)

```powershell
cd "C:\Git\Corpus Architect"
python -m corpus_architect run `
  --request live/e2e_request.json `
  --harvester "C:\Git\Dataset Harvester\gemma_dataset_harvester.py" `
  --llm-config live/e2e_llm_config.yaml
```

- Request: `python_io_exec` verifier, search "Codeforces Python Submissions",
  top_k 2, max 100 samples/dataset, timeout 600, workers 1; four criteria
  (min_new_rows 50, max_dup_ratio 0.7, require_providers huggingface,
  min_test_pass_rate 0.4).
- Expect: one cold-cache schema call (~35–60 s), then the executor running real
  programs (~75 ms/pair; bounded by the 10 s/record budget). Wall time: minutes.
- The wrapper orchestrates FOUR harvester invocations (open/harvest/export/clear);
  exit-2 (lock held) is retried 3× then `blocked`. Re-running is safe (idempotent
  tombstone, version-stable harvest skip).
- `run` exits 0 when the attempt record persists (even if the verdict is
  `blocked`/`request-more`); exit 1 only for operator errors (bad request,
  missing harvester, unresolved llm config).

## 4. What to observe (the review checklist)

Record the actuals in the evidence note (§5). Workspace:
`attempts/REQ-2026-12-12-001/attempt-1/`.

| # | Item | Where | Expectation |
|---|---|---|---|
| E1 | Chain completed | run exit code, console | exit 0; the four invocations ran |
| E2 | Attempt record valid | `attempt_record.json` | schema-valid; handoff = the request verbatim; verdict has confidence/criteria_results/approved_datasets; outcome set |
| E3 | Invocation rail | `invocations.json` | four calls (open/harvest/export/clear), argv/exit/timing; ≤1 action lever each |
| E4 | Criteria evaluated | verdict.criteria_results | C-01/02/03 from the manifest; **C-04 from `executed_test_stats`** (io_exec ran) — satisfied per the real pass rate, evidence cites numbers |
| E5 | Confidence + routing | verdict.confidence, outcome | confidence = satisfied/4; ≥0.75 → pass-to-architect, else request-more/exhausted |
| E6 | Executor stats | HV `harvest_manifest.json` datasets[].executed_test_stats | records_attempted/passed/failed, pairs, gate_rejections, timeouts — real numbers |
| E7 | D1 approvals | verdict.approved_datasets | **likely EMPTY** — the Codeforces family is REVIEW/LICENSE_MISSING (F6 accepted private/internal, but D1 excludes REVIEW from auto-approval). Empty approvals + pass-to-architect is correct (the owner decides submit/return). |
| E8 | Tombstone lifecycle | HV `--list-requests` (with the attempt config) | cleared on terminal outcome; open if request-more |
| E9 | Lessons + protocol | `lessons_learned.jsonl`, `qaqc_protocol.md`, `request.json` | present; excluded REVIEW datasets surfaced |
| E10 | Hygiene | process/temp census | no orphan python children, no leftover harness temp dirs |
| E11 | Export gate | HV `export_gate_report.json` | REVIEW/LICENSE_MISSING for the Codeforces sources (expected, F6); no unexpected BLOCKED |

## 5. Evidence + decision gate

1. Write `qa_qc/reports/CA-LOOP-1_E2E_2026-12-12.md` (CA) — the E1–E11 actuals,
   the attempt_record.json + invocations.json content, the executor stats, the
   console log. Keep the scratch workspace until the decision is recorded.
2. **Owner decision (recorded in the CA cycle log):**
   - (a) the chain is validated → proceed to v2 / production opt-in planning;
   - (b) a defect surfaced → preserve scratch + evidence, report to the architect
     (a new finding, not a pass/fail judgment);
   - (c) the verdict/routing semantics need refinement (e.g. the deviation-3
     nuance, the providers narrowness) → queue the v2 carries.
3. The architect appends the cycle-log entry. **Nothing opts into production by
   default.**

## 6. Fences

- Scratch only (`CA/attempts/`); never production paths; never commit the scratch
  (gitignored).
- The executor runs UNTRUSTED harvested code under the owner-accepted EXEC-1B
  residual posture (blast-radius limitation, NOT a boundary; static gate +
  bounded subprocess). Run on the owner's machine; review E6/E7; keep scratch
  until decided. Documented escape residuals are EXEC-1C targets, not blockers.
- If anything looks like a HARNESS/WRAPPER defect (a schema-invalid record, a
  combined-lever invocation, a stranded tombstone, an undocumented gate escape,
  orphans): STOP, preserve evidence, report to the architect.
