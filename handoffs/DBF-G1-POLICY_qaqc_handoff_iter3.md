# QAQC Handoff — `DBF-G1-POLICY` (iteration 3, evidence-gap re-verification)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-17 by the Architect (session model, `opencode-go/deepseek-v4.1-flash`)
> **Repo:** `C:\Git\Corpus Architect` (HEAD `b605936` + this handoff/probe commit; Harvester `C:\Git\Dataset Harvester` READ-ONLY)
> **Trigger:** QAQC iteration 2 (`qa_qc/reports/DBF-G1-POLICY_iter2_qa.md`) **FAIL** —
> FAILURE 1 was an **evidence gap only**: P1–P7 were corroborated and no source
> defect was established, but the five mandated adversarial vectors (§4 item 6 of
> the iter2 handoff) were not independently executed. Source is unchanged since
> `b605936`.
> **Task:** independently execute and evidence those five vectors plus re-confirm
> the battery/fences, then return PASS/FAIL on P1–P8.

---

## 1. Your role

You are **QAQC** (GPT-6 Luna; coder GLM 5.3 — different families). Verify
independently; skepticism, not repair. **Write only under
`C:\Git\Corpus Architect\qa_qc\reports\`** (absolute paths; your session cwd is
the Harvester repo — NEVER create or write any file inside
`C:\Git\Dataset Harvester`; verify it is clean before returning). No commits; no
task-file edits; mutations on COPIES.

---

## 2. Binding inputs

- `handoffs/DBF-G1-POLICY_coder_handoff.md` (P1–P8) and
  `handoffs/DBF-G1-POLICY_coder_handoff_iter2.md` (F1/F2, K1–K3).
- `qa_qc/reports/DBF-G1-POLICY_iter1_qa.md` (iter1 FAILURE 1 — fixed in iter2).
- `qa_qc/reports/DBF-G1-POLICY_iter2_qa.md` (iter2 FAILURE 1 — evidence gap).
- `qa_qc/reports/DBF-G1-POLICY_iter2_coder.md` (iter2 fix report).
- `docs/DESIGN_DATABASE_FINALIZATION.md` §1–§3; Harvester agreement G1 row.

---

## 3. State at dispatch

- HEAD: `b605936` (+ this commit adding the iter3 handoff and a second probe;
  no source commits). Working tree: coder iter2 changes to
  `corpus_architect/license_policy.py` and `tests/test_license_policy.py`
  (uncommitted), untracked `qa_qc/reports/DBF-G1-POLICY_iter2_coder.md` and
  `qa_qc/reports/DBF-G1-POLICY_iter2_qa.md`; Harvester repo clean.
- Architect-observed battery (reproduce yourself): `python -m pytest tests -q`
  -> **378 passed**; `python -m pyflakes corpus_architect tests` -> exit 0;
  `python -m corpus_architect --version` -> `corpus-architect 0.8.0`; both
  schemas compile; `schemas/`, `docs/`, `tests/fixtures/`, `README.md`,
  `LICENSE` byte-identical vs `7ac8d6f`; CR=0 on changed files; no new
  dependency; Harvester clean.

---

## 4. Executable instruments to run (architect-written; quoted output required)

Run from `C:\Git\Corpus Architect`:

1. `python qa_qc/reports/DBF-G1-POLICY_iter1_qa_evidence/probe_g1.py`
   — expected **66 passed, 0 failed**: battery, fences, test integrity,
   snapshot validation matrix (incl. non-string decisions + mixed-type unknown
   keys), CLI malformed-decision proof, fake-harvester flows (success /
   conflict / already_applied / unmatched / block decision / no-policy),
   reference-gated real-Harvester contract test, and six copy-based mutants
   (a–f) + pristine control.
2. `python qa_qc/reports/DBF-G1-POLICY_iter1_qa_evidence/probe_g1_adversarial.py`
   — expected **16 passed, 0 failed**. Self-contained fake-harvester stub
   (independent of production code) covering exactly the five vectors:
   - **A. Two-entry partial apply**: contributors `org/a` + `org/c` matched,
     `org/b` unlisted; stub `--decide-license` for `org/c` returns rc 1 (decision
     not recorded) while `org/a` succeeds. Checks: bounded `LicensePolicyError`
     with `apply_failed=1`; phases = open-request, harvest, discovery
     export-check, 2× decide-license, final export-check (no clear-request);
     receipt `status=blocked`, counts `applied=1, apply_failed=1, unlisted=1`;
     entries `org/a` `applied` exit 0 final `ALLOWED/DECISION_ALLOW`, `org/c`
     `apply_failed` exit 1 final `REVIEW/LICENSE_MISSING`; rail decide exits
     `[0, 1]`; receipt + frozen snapshot (byte-identical) + invocations.json
     present; **no `attempt_record.json`, no `lessons_learned.jsonl`**; only
     `org/a` decision appended; discovery preserved pre-apply and final report
     correct.
   - **B1. Final verdict/reason overwritten**: applied `org/a` shown in final
     report as `(ALLOWED, LICENSED)` -> bounded `LicensePolicyError`
     `verify_failed=1`; receipt `blocked`, counts `verify_failed=1, applied=0`;
     entry `verify_failed`, `cli_exit_code=0`, final `(ALLOWED, LICENSED)`; no
     record/lessons/clear-request; decide + 2 export-checks in rail.
   - **B2. Final contributor missing**: applied `org/a` dropped from final
     report -> `verify_failed=1`, entry `verify_failed` final
     `(None, None)`, no record/lessons/clear-request.
   - **C. Duplicate snapshot keys**: loader raises bounded `LicensePolicyError`
     `duplicate entry key` (single line ≤400); CLI `run --license-policy <dup>`
     exits 1 with ONE bounded `error:` line, no Traceback/TypeError, no
     `attempts/` workspace dir, no Harvester invocation.
   - **D. Case-differing dataset id**: snapshot id `ORG/A` vs contributor
     `org/a` -> no CLI call, `decisions.jsonl` absent, receipt `status=applied`,
     counts `unmatched=1, unlisted=2, applied=0`, entry `unmatched` exit `None`;
     final report `org/a` stays `REVIEW/LICENSE_MISSING`, `approved_datasets=[]`;
     record persists; no error.
   - **E. Valid absent 40-hex revision**: snapshot revision `c*40` (regex-
     validated `^[0-9a-f]{40}$`, absent from contributors) -> `unmatched`, no
     CLI call, no failure; record persists; receipt counts `unmatched=1,
     unlisted=2`, approved `[]`.

Both probes are ARCHITECT-written: run them, read their sources (inspect the
stub/assertions for probe-specific special-casing), and do NOT trust them
blindly.

---

## 5. Independent hand-checks to perform (quote real output in the report)

1. Run both probes above and quote their `SUMMARY` lines plus the per-vector
   PASS lines.
2. Independently reproduce the battery and fences with your own commands:
   `python -m pytest tests -q` (378 passed); `python -m pyflakes corpus_architect tests`
   (0); `python -m corpus_architect --version` (0.8.0); both schemas compile;
   `git diff 7ac8d6f -- schemas docs tests/fixtures README.md LICENSE` empty;
   `git diff 7ac8d6f -- tests/test_cli_wrapper.py` empty and
   `git diff 7ac8d6f -- tests/test_license_policy.py` additive-only (no existing
   test removed/changed/skipped); CR=0 on the two changed source/test files;
   `git status --porcelain -uall` scope; `git -C C:\Git\Dataset Harvester status --porcelain`
   empty.
3. Independently spot-run at least two of the five vectors outside the probe
   (e.g. write your own small script under `C:\Git\Corpus Architect\qa_qc\reports\`
   or run a targeted Python one-off against `state`/temp dirs: duplicate-key
   loader error; case-differing id or absent revision via the existing tests
   plus a direct `load_policy_snapshot`/`match_and_apply` call), and quote the
   output. Confirm each of A–E behaves as specified and none exposes a source
   defect.
4. Confirm the reference-gated real-Harvester contract test ran (not skipped)
   with pass/deselect counts, and Harvester repo is clean at return.

---

## 6. Verdict rules

PASS only if the battery reproduces, both probes pass (66/0 and 16/0), the five
vectors A–E are independently evidenced with the required artifact/absence
assertions, validation is not weakened, fences/Harvester cleanliness hold, and
no material defect survives. FAIL only for a material defect or unmet P1–P8
criterion with a reproduction and an acceptance-testable required change.

---

## 7. Return contract

Write `C:\Git\Corpus Architect\qa_qc\reports\DBF-G1-POLICY_iter3_qa.md`; end the
file and your chat reply with the exact `=== HANDOFF RETURN ===` block:
TASK/ROLE/ITERATION(3)/MODE/BASE_COMMIT/HEAD_AT_RETURN/TREE_AT_RETURN/
REPORT_PATH, BATTERY (pytest count, pyflakes, version, schemas compile,
schema-fenced, harvester-untouched, scope, eol), PROBE (both probes' executed
checks + results; mutants + control; reference test counts), HAND_CHECKS (one
line per §5 item 1–4 and per vector A–E), CRITERIA P1..P8 MET/UNMET with
evidence, MUTANTS (a–f + control), FINDINGS (material/observation with
`file:line`), VERDICT PASS|FAIL. If PASS, state CR=0. FAIL requires at least one
numbered FAILURES entry with evidence and an acceptance-testable required
change.
