# Coder Handoff — `CA-V2-FEEDBACK` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-14 by the Architect (session model, `opencode-go/deepseek-v4.1-flash`)
> **Repo:** `C:\Git\Corpus Architect` (base `51474ee`, baseline **302 passed**, version 0.6.0)
> **Working tree at issue:** CLEAN
> **Authority:** owner decision 2026-12-14 — the reference-first lessons summary is a
> **CLI `lessons` subcommand** printing a deterministic digest to **stdout**, reading
> the request-level `lessons_learned.jsonl` only. It **never** changes category
> selection (active feedback deferred, CONTRACT §9 q5). Read-only: no files written,
> no network, no schema change.

---

## 1. Your role

You are the **CODER**. Implement one small, read-only feature: a lessons
summarizer and the `lessons` CLI subcommand. Add offline tests. Do not change the
existing `run`/`validate` behavior, the schema, the judge, the refine rules, or the
loop. An independent QAQC pass follows.

Rules: schema FENCED (`schemas/` byte-identical); no docs/fixtures/README/LICENSE
change; no change to `loop.py`, `judge.py`, `refine.py`, `evaluate.py`, `runner.py`,
`configgen.py`, `request.py`; no new dependency; no commits; UTF-8/LF (CR=0); tests
offline; harvester READ-ONLY.

---

## 2. Acceptance criteria (verbatim)

> **F1 — `feedback.py` (pure, read-only).** New `corpus_architect/feedback.py`:
> - `LESSONS_FILENAME = "lessons_learned.jsonl"` (pin equal to `loop.LESSONS_FILENAME`
>   in a test).
> - `load_lessons(request_dir: Path | str) -> tuple[list[dict], int]`: read
>   `<request_dir>/lessons_learned.jsonl`; blank lines skipped; each line must be a
>   JSON object (a non-JSON / non-object line increments the returned `malformed`
>   count and is skipped — never crash); a **missing lessons file** returns
>   `([], 0)`; a **missing/non-directory** `request_dir` raises a bounded
>   `FeedbackError` (new, a `CorpusArchitectError`).
> - `summarize_lessons(entries, malformed=0) -> dict`: deterministic, defensive
>   over partial entries. Keys: `request_id` (first unique or None), `attempts`
>   (count), `outcomes` (dict outcome→count, sorted), `categories` (category→
>   {attempts, outcomes}), `criteria` (criterion_id→{satisfied, failed}, from
>   `verdict.criteria`), `confidence` ({min, max, last} or None where absent),
>   `approved_datasets` (sorted unique), `excluded` (reason→count, from
>   `excluded_datasets[].reason`), `refine` ({proposed, skipped, reasons} from the
>   `refine` block; `never` invent it when absent), `malformed`.
> - `render_markdown(summary) -> str`: deterministic Markdown sections (header,
>   attempts/outcomes, categories, criteria, confidence, approved datasets,
>   exclusions, refine, malformed-if-any) ending with the exact line
>   `_Reference only — this summary does not change category selection (CA-V2-FEEDBACK)._`
> - `render_json(summary) -> str`: `json.dumps(summary, indent=2, sort_keys=True,
>   allow_nan=False) + "\n"`.
>
> **F2 — CLI `lessons`.** `corpus-architect lessons --request-dir DIR
> [--format md|json]` (default `md`) prints the summary to **stdout** and exits 0.
> It must NOT call `load_request`, resolve an LLM, or invoke the harvester — handle
> the subcommand **before** the existing `load_request` path in `cli.main`. A
> missing/non-directory DIR exits 1 with one bounded `error: ...` line (no
> traceback). `run` and `validate` are byte-behavior-identical.
>
> **F3 — read-only, reference-first.** The command writes no files and opens no
> socket; it only reads `lessons_learned.jsonl`. It never edits a request, record,
> or category selection.
>
> **F4 — tests.** New `tests/test_feedback.py`: loading (blank, malformed counted,
> missing file → empty, missing dir → `FeedbackError`); summarization over synthetic
> pass/refine/request-more entries (outcome/category/criterion counts, unique
> approved, exclusion reasons, confidence min/max/last, refine proposed/skipped/
> reasons, malformed); Markdown determinism + the exact reference-only footer; JSON
> round-trip; CLI `lessons` md + json, a missing-dir exit-1 bounded line, and a
> no-files-written assertion. Falsification on copies: (a) replace the per-outcome
> counting with `attempts` for every key → the counts test goes red; (b) stop
> counting malformed lines → that test goes red; (c) remove the reference-only
> footer → the Markdown test goes red.
>
> **F5 — battery + fences.** **302 prior tests green** + the new tests; pyflakes 0;
> both schemas compile; `schemas/`, `docs/`, fixtures, README, LICENSE,
> `loop.py`, `judge.py`, `refine.py`, `evaluate.py`, `runner.py`, `configgen.py`,
> `request.py` byte-identical; harvester UNTOUCHED; no new dependency; CR=0;
> version **`0.7.0`** in both literals with the drift pin green.

---

## 3. Binding context

- The lessons entry shape (written by `loop._append_lessons`): `request_id`,
  `attempt`, `recorded_at`, `ask{category, search_query, verifier, criteria}`,
  `measured`, `verdict{accepted, confidence, criteria{id: bool}}`, `outcome`,
  `approved_datasets[]`, `excluded_datasets[{dataset_id, reason}]`, and the optional
  `refine{proposed, rationale, reason}` (CA-V2-REFINE). Do not assume every entry has
  every key.
- `cli.main` currently calls `load_request(args.request)` unconditionally; restructure
  so `lessons` short-circuits first. Keep `validate`/`run` untouched.
- `errors.py`: add `FeedbackError(CorpusArchitectError)`.
- No schema change: this is a CLI artifact over an existing append-only file.
- "Reference-first": the footer and the docs/comments must make clear the summary is
  advisory to the architect's planning, not an automatic category selector.

---

## 4. Expected file set

- New: `corpus_architect/feedback.py`, `tests/test_feedback.py`,
  `qa_qc/reports/CA-V2-FEEDBACK_iter1_coder.md`.
- Modified: `corpus_architect/cli.py` (the `lessons` subcommand + dispatch order),
  `corpus_architect/errors.py` (`FeedbackError`), `pyproject.toml` and
  `corpus_architect/__init__.py` (0.7.0).
- Fenced byte-identical: `schemas/`, `docs/`, `tests/fixtures/`, README, LICENSE,
  dotfiles, `.github/`, `qa_qc/cycle_log.md`, `loop.py`, `judge.py`, `refine.py`,
  `evaluate.py`, `runner.py`, `configgen.py`, `request.py`, the harvester repo.

---

## 5. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes corpus_architect tests
python -m corpus_architect --version
python -m corpus_architect lessons --request-dir attempts/REQ-2026-12-12-001 --format md
python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
git status --porcelain -uall
git -C "C:\Git\Dataset Harvester" status --porcelain
git diff 51474ee -- schemas docs tests/fixtures README.md LICENSE corpus_architect/loop.py corpus_architect/judge.py corpus_architect/refine.py corpus_architect/evaluate.py corpus_architect/runner.py corpus_architect/configgen.py corpus_architect/request.py
```

The live `lessons` run over `attempts/REQ-2026-12-12-001` is a read-only smoke (one
attempt, outcome recorded); confirm it prints and the request dir is unchanged.

---

## 6. Return contract

Leave the tree dirty. Write `qa_qc/reports/CA-V2-FEEDBACK_iter1_coder.md` and end it
and your chat reply with:

```
=== HANDOFF RETURN ===
TASK: CA-V2-FEEDBACK — reference-first lessons summary CLI
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 51474ee
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/CA-V2-FEEDBACK_iter1_coder.md
BATTERY:
  pytest:           PASS <n> passed | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS corpus-architect 0.7.0 | FAIL
  schemas-compile:  PASS | FAIL
  live-lessons:     PASS <observed first line> | FAIL
  schema-fenced:    PASS byte-identical | FAIL
  harvester-untouched: PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  F1 .. F5          MET | UNMET — <one-line evidence each>
NEW_TESTS:
  - <test id> — <what it pins>
FILES_CHANGED:
  - <path> — <what changed>
MUTANTS:
  - (a) flat outcome counts — KILLED by <test> | SURVIVED
  - (b) no malformed count — KILLED by <test> | SURVIVED
  - (c) no reference-only footer — KILLED by <test> | SURVIVED
DEVIATIONS: NONE | <one line each>
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```
