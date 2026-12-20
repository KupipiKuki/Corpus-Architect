"""The deterministic loop — one attempt, end to end (design §3, P1-P10).

Sequence per invocation (D4: exactly one attempt; the caller re-invokes):
validate + full-match the request (done by the caller), resolve the
attempt workspace, persist request.json + qaqc_protocol.md, generate the
configs, open the tombstone, harvest (with the D5 exit-2 retry), export-
check, collect + measure + evaluate, build the ADVISORY suitability
review (CA-V2-JUDGE: a separate optional judge endpoint; unconfigured =>
D3 skip with the J1 shape; never a verdict input), route (CA-V2-REFINE:
below the gate the route is the deterministic tightening-only refine — a
schema-legal refine_proposal when a rule applies, request-more
otherwise, and terminal exhausted past the REFINE_MAX_ATTEMPTS cap),
persist and schema-validate attempt_record.json, append the lessons_learned.jsonl
entry, then clear the tombstone on a TERMINAL outcome only (P10).

The full rail (every subprocess invocation with phase/argv/exit_code/
started/elapsed_s) rides the workspace as invocations.json; the attempt
record's `invocation` block carries the decisive harvest call (the schema
holds ONE invocation object; schemas/attempt_record.schema.json is no
longer byte-fenced - CA-V2-SCHEMA extended it additively with two
optional top-level objects, the invocation block unchanged).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Mapping, NamedTuple

from . import evaluate, refine, runner
from . import judge as judge_module
from . import license_policy as license_policy_module
from . import lifecycle as lifecycle_module
from .configgen import CONFIG_FILENAME, OUTPUT_DIRNAME, generate_configs, redact_config_api_key
from .errors import CorpusArchitectError, LicensePolicyError, RecordError, WorkspaceError
from .lifecycle import TERMINAL_OUTCOMES  # the authoritative G2 definition
from .request import validate_attempt_record

RECORD_FILENAME = "attempt_record.json"
REQUEST_FILENAME = "request.json"
PROTOCOL_FILENAME = "qaqc_protocol.md"
RAIL_FILENAME = "invocations.json"
LESSONS_FILENAME = "lessons_learned.jsonl"
MANIFEST_FILENAME = "harvest_manifest.json"
EXPORT_REPORT_FILENAME = "export_gate_report.json"

# P10: outcomes that close the request; request-more (and the v2 refine
# route) leave it OPEN for the caller's re-invocation. DBF-G2-LIFECYCLE:
# the authoritative definition lives in lifecycle.py (the request-level
# close semantics); the import above re-exports it as loop.TERMINAL_OUTCOMES.

_ATTEMPT_DIR_RE = re.compile(r"^attempt-([0-9]+)$")

# CA-V2-REFINE (R3): the below-gate skip reasons, shared by the live run
# and the G2 recovery lessons rebuild (identical strings, one source).
_SOURCE_EXHAUSTED_SKIP = (
    "source exhausted: the declared sources returned no new rows; a source "
    "change is R1-deferred, so no refine proposal"
)
_NO_TIGHTENING_SKIP = (
    "no expressible tightening: no failed max_dup_ratio with "
    "shape.seq_len >= 2 and no swappable failed min_test_pass_rate "
    "criterion (tightening-only rule table)"
)


def _cap_skip_reason(attempt: int) -> str:
    return (
        f"attempt cap: attempt {attempt} exceeds REFINE_MAX_ATTEMPTS "
        f"({refine.REFINE_MAX_ATTEMPTS}) refine proposals; no further proposal"
    )


class AttemptResult(NamedTuple):
    """The loop's deliverables: the persisted record and its locations.

    DBF-G2-LIFECYCLE: `replayed` marks a sealed identical-payload replay —
    the existing record returned unchanged, no new invocations/lessons.
    """

    record: dict[str, Any]
    attempt_dir: Path
    request_dir: Path
    rail: list[dict[str, Any]]
    replayed: bool = False


class _Dirs(NamedTuple):
    attempt_dir: Path
    request_dir: Path
    attempt: int


def resolve_dirs(request: Mapping[str, Any], attempt: int | None) -> _Dirs:
    """Workspace layout per the attempts/<request>/attempt-<n>/ convention.

    workspace.request_dir either already names the attempt dir (its last
    component is attempt-<n>) or is the request-level dir the attempt dir
    is created under. --attempt N overrides the embedded/derived number.
    """
    raw = request["workspace"]["request_dir"]
    base = Path(raw)
    if not raw.strip() or base.is_absolute():
        raise CorpusArchitectError(
            f"workspace.request_dir must be a relative path under the working directory, got {raw!r}"
        )
    match = _ATTEMPT_DIR_RE.match(base.name)
    default_attempt = int(match.group(1)) if match else 1
    number = default_attempt if attempt is None else attempt
    if number < 1:
        raise CorpusArchitectError(f"--attempt must be >= 1, got {number}")
    if match:
        return _Dirs(attempt_dir=base.parent / f"attempt-{number}", request_dir=base.parent, attempt=number)
    return _Dirs(attempt_dir=base / f"attempt-{number}", request_dir=base, attempt=number)


def write_protocol(request: Mapping[str, Any], attempt_dir: Path) -> Path:
    """Persist qaqc_protocol.md: the declared criteria AS the protocol.

    CA-V2-JUDGE: the emitted block now names the ADVISORY suitability
    judge truthfully (design option C) — the CA-V2-SCHEMA-HARDEN freeze
    on the v1 "deterministic evaluation only" phrasing is lifted by this
    task because that phrasing is now false. The declared criteria stay
    the protocol and the 0.75 gate stays the owner rule.
    """
    lines = [
        f"# QAQC protocol — {request['request_id']} attempt ({Path(attempt_dir).name})",
        "",
        "CLI-wrapper protocol (docs/DESIGN_CLI_WRAPPER_V1.md §1,",
        "DESIGN_CLI_WRAPPER_V2.md §2): the declared criteria ARE the protocol;",
        "evaluation is deterministic, PLUS an ADVISORY semantic suitability judge",
        "(design option C) that reviews a deterministic 5-row sample (3 train /",
        "2 eval, owner decision D1) through a SEPARATE judge endpoint — nothing is",
        "sent without an explicit judge config (owner decision D3), and the review",
        "never changes the verdict: the suitability judgement beyond the criteria",
        "is the primary architect's on a pass-to-architect verdict. Gate:",
        "confidence >= 0.75 (owner rule, CONTRACT.md §9b/§9d).",
        "",
        "## Declared criteria",
        "",
    ]
    for criterion in request["criteria"]:
        check = criterion["check"]
        detail = check.get("value", check.get("providers"))
        lines.append(f"- **{criterion['id']}** — {criterion['description']} "
                     f"(check: `{check['type']}` = `{detail}`)")
    lines += [
        "",
        "## Evaluation rules",
        "",
        "- (a) one result per declared criterion, exactly once.",
        "- (b) confidence = satisfied / declared.",
        "- (c) a min_test_pass_rate criterion never silently passes: without the",
        "  EXEC-1 `python_io_exec` stats it is unsatisfied with verifier-unavailable",
        "  evidence.",
        "- (d) confidence >= 0.75 routes to pass-to-architect unconditionally;",
        "  below: refine or request-more (non-terminal), or exhausted/blocked",
        "  when terminal.",
        "- (e) below the gate the CA routes deterministically (CA-V2-REFINE):",
        "  a tightening-only refine proposal — a failed max_dup_ratio halves",
        "  shape.seq_len; a failed min_test_pass_rate swaps the python verifier",
        "  — or request-more with NO proposal when no tightening is expressible",
        "  (too few rows / missing provider are source questions, R1-deferred);",
        "  at most 3 refine proposals per request (REFINE_MAX_ATTEMPTS), past",
        "  the cap the outcome is terminal exhausted; the owner approves the",
        "  refined request and the caller re-invokes (D4, never auto-loops).",
        "- accepted = confidence >= 0.75 AND mechanical-pass (no BLOCKED export",
        "  contributor, no view failures; REVIEW is owner-resolved, design D6).",
        "- approvals (D1): HARVESTED, records_saved > 0, export verdict ALLOWED;",
        "  REVIEW/BLOCKED excluded and surfaced in lessons_learned.jsonl.",
        "",
    ]
    path = attempt_dir / PROTOCOL_FILENAME
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def _load_json(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def _harvest_failure_outcome() -> str:
    """CA-V2-CARRIES (f): the dead harvest_exit param removed — every harvest
    failure (nonzero exit, or exit 0 with no manifest) routes blocked; the
    exit code is never itself a verdict (D5)."""
    return "blocked"


def _write_rail(attempt_dir: Path, rail: list[dict[str, Any]]) -> None:
    (attempt_dir / RAIL_FILENAME).write_text(
        json.dumps(rail, indent=2) + "\n", encoding="utf-8"
    )


def _apply_license_policy(
    request: Mapping[str, Any],
    dirs: _Dirs,
    harvester: Path,
    config_path: str,
    rail: list[dict[str, Any]],
    policy: license_policy_module.PolicySnapshot,
    note=None,
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """DBF-G1-POLICY (design §3.2, with-snapshot flow): discovery
    export-check (preserved at export_gate_report.discovery.json) ->
    exact-key match/apply via runner.decide_license -> final export-check
    -> verify -> receipt. Any conflict/apply_failed/verify_failed BLOCKS
    finalization: the receipt (partial outcomes) + frozen snapshot +
    rail are persisted, then a bounded LicensePolicyError is raised BEFORE
    any record build/validation/persist (no record, no seal). Success
    returns (final report, the additive lessons license_policy block).
    DBF-G2-LIFECYCLE: `note` is the incremental-rail callback (each
    invocation is persisted as it happens); None keeps the legacy rail."""
    category = request["category"]
    output_dir = dirs.attempt_dir / OUTPUT_DIRNAME

    def _add(entry: dict[str, Any]) -> None:
        rail.append(entry)
        if note is not None:
            note(entry)

    license_policy_module.freeze_snapshot(policy, dirs.attempt_dir)
    # 1. Discovery: the existing export-check call, report preserved.
    _add(runner.export_check(harvester, config_path))
    discovery_path = output_dir / EXPORT_REPORT_FILENAME
    discovery_report = _load_json(discovery_path)
    if discovery_path.is_file():
        (output_dir / license_policy_module.DISCOVERY_REPORT_FILENAME).write_bytes(
            discovery_path.read_bytes()
        )
    contributors = license_policy_module.contributors_of(discovery_report, category)
    # 2. Exact-key match + application (one rail entry per decide-license).
    results = license_policy_module.match_and_apply(
        harvester, config_path, policy, contributors, rail, note=note
    )
    # 3. Final check: the report the existing evaluation reads below.
    _add(runner.export_check(harvester, config_path))
    final_report = _load_json(output_dir / EXPORT_REPORT_FILENAME)
    license_policy_module.verify_final(final_report, category, results)
    receipt = license_policy_module.build_receipt(
        policy,
        config_path=config_path,
        state_db=license_policy_module.config_state_db(config_path),
        contributors=contributors,
        results=results,
        discovery_report_path=output_dir / license_policy_module.DISCOVERY_REPORT_FILENAME,
        final_report_path=output_dir / EXPORT_REPORT_FILENAME,
    )
    receipt_path = license_policy_module.write_receipt(dirs.attempt_dir, receipt)
    if receipt["status"] == "blocked":
        _write_rail(dirs.attempt_dir, rail)
        counts = ", ".join(f"{key}={value}" for key, value in receipt["counts"].items() if value)
        raise LicensePolicyError(
            f"license policy blocked finalization for {request['request_id']} "
            f"attempt {dirs.attempt} ({counts}); receipt: {receipt_path.as_posix()}"
        )
    return final_report, license_policy_module.lessons_block(receipt, dirs.attempt_dir)


def run_attempt(
    request: Mapping[str, Any],
    harvester: Path | str,
    llm: Mapping[str, str],
    attempt: int | None = None,
    *,
    backoff_s: float = runner.HARVEST_BACKOFF_BASE_S,
    max_attempts: int = runner.HARVEST_MAX_ATTEMPTS,
    judge: Mapping[str, str] | None = None,
    judge_caller=None,
    judge_seed: int = judge_module.DEFAULT_JUDGE_SEED,
    license_policy: license_policy_module.PolicySnapshot | None = None,
    actor: str | None = None,
    authorize_attempt: str | None = None,
    lifecycle: bool = False,
) -> AttemptResult:
    """Execute one attempt of the deterministic loop and persist everything.

    `request` must already be load_request()-validated. Returns the
    AttemptResult; raises CorpusArchitectError on workspace/record faults.
    CA-V2-CARRIES (f): `max_attempts` (the D5 exit-2 retry budget) is
    threaded into the retry and into the exit-2 reason — no hardcoded lie
    when a caller overrides it.
    CA-V2-JUDGE: `judge`/`judge_caller`/`judge_seed` thread the ADVISORY
    suitability review (judge=None is the D3 skip; the review rides the
    record as suitability_review and NEVER touches the verdict).
    DBF-G1-POLICY: `license_policy` (a validated PolicySnapshot; None is
    the unchanged single-export-check flow) threads the pre-export
    discovery -> --decide-license -> final-verify phase; a block
    condition (conflict/apply_failed/verify_failed) raises a bounded
    LicensePolicyError BEFORE any record is built (no record, no seal).
    DBF-G2-LIFECYCLE: `lifecycle=True` enables the G2 request lifecycle
    (design §4.4) — the per-request advisory lock, the sealed-identical
    replay, conflicting-payload refusal, valid-unsealed-record recovery,
    the caller authorization check (`actor` + `authorize_attempt`) and
    the idempotent finalization tail (seal + request_status.json). The
    CLI `run` command always enables it; `lifecycle=False` (default)
    keeps the pre-G2 library contract byte-identical.
    """
    if max_attempts < 1:
        raise CorpusArchitectError(f"max_attempts must be >= 1, got {max_attempts}")
    harvester = Path(harvester)
    if not harvester.is_file():
        raise CorpusArchitectError(f"harvester script not found: {harvester}")
    dirs = resolve_dirs(request, attempt)

    def _mkdir() -> None:
        try:
            dirs.attempt_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise WorkspaceError(f"attempt workspace could not be created: {exc}") from exc

    def _execute(lifecycle_enabled: bool) -> AttemptResult:
        return _execute_attempt(
            request,
            harvester,
            llm,
            dirs,
            backoff_s=backoff_s,
            max_attempts=max_attempts,
            judge=judge,
            judge_caller=judge_caller,
            judge_seed=judge_seed,
            license_policy=license_policy,
            lifecycle=lifecycle_enabled,
        )

    if not lifecycle:
        _mkdir()
        return _execute(False)
    # DBF-G2-LIFECYCLE (L4): the per-request advisory lock serializes
    # duplicate invocations of the same request for the whole run (the OS
    # releases it on crash); the pre-run check decides replay / conflict /
    # recovery / authorization before anything is written — a refused run
    # leaves no attempt dir behind.
    with lifecycle_module.request_lock(dirs.request_dir):
        # DBF-G5-EVIDENCE (V1): the redaction also covers the G2
        # replay/recovery returns — those paths return an attempt whose
        # durable config was written by an EARLIER invocation, so a
        # crash-left live key must not survive the replay.
        try:
            decision = lifecycle_module.pre_run_check(
                request,
                request_dir=dirs.request_dir,
                attempt_dir=dirs.attempt_dir,
                attempt=dirs.attempt,
                harvester=harvester,
                actor=actor,
                authorize_attempt=authorize_attempt,
                lessons_entry_builder=recovery_lessons_entry,
            )
            if decision is not None:
                return AttemptResult(
                    record=decision.record,
                    attempt_dir=dirs.attempt_dir,
                    request_dir=dirs.request_dir,
                    rail=decision.rail,
                    replayed=decision.replayed,
                )
            _mkdir()
            return _execute(True)
        finally:
            _redact_config_after_attempt(dirs.attempt_dir)


def _redact_config_after_attempt(attempt_dir: Path) -> None:
    """DBF-G5-EVIDENCE (V1): redact the durable generated config's
    ``local_llm.api_key`` on EVERY exit path of the attempt — normal
    completion, a G1 policy block, an exception after config generation,
    and the G2 replay/recovery returns. Best-effort by design: a redaction
    fault (e.g. an unparseable crash-left config) must NEVER mask the
    in-flight attempt exception; the strict redaction + verification is the
    evidence freeze (V2), which refuses to hash an unredacted config it
    cannot fix. A missing config is a no-op (nothing was generated)."""
    try:
        redact_config_api_key(attempt_dir / CONFIG_FILENAME)
    except Exception:
        pass  # never mask the in-flight exception; freeze enforces strictly


def _execute_attempt(
    request: Mapping[str, Any],
    harvester: Path,
    llm: Mapping[str, str],
    dirs: _Dirs,
    *,
    backoff_s: float,
    max_attempts: int,
    judge: Mapping[str, str] | None,
    judge_caller,
    judge_seed: int,
    license_policy: license_policy_module.PolicySnapshot | None,
    lifecycle: bool,
) -> AttemptResult:
    """The attempt body wrapped in the DBF-G5-EVIDENCE (V1) redaction
    finally: whatever the body does — normal success, a G1 policy block,
    any exception after the config was generated — the durable
    ``categories.yaml`` leaves this invocation with ``local_llm.api_key``
    redacted to ``""`` (best-effort, never masking the original exception)."""
    try:
        return _execute_attempt_body(
            request,
            harvester,
            llm,
            dirs,
            backoff_s=backoff_s,
            max_attempts=max_attempts,
            judge=judge,
            judge_caller=judge_caller,
            judge_seed=judge_seed,
            license_policy=license_policy,
            lifecycle=lifecycle,
        )
    finally:
        _redact_config_after_attempt(dirs.attempt_dir)


def _execute_attempt_body(
    request: Mapping[str, Any],
    harvester: Path,
    llm: Mapping[str, str],
    dirs: _Dirs,
    *,
    backoff_s: float,
    max_attempts: int,
    judge: Mapping[str, str] | None,
    judge_caller,
    judge_seed: int,
    license_policy: license_policy_module.PolicySnapshot | None,
    lifecycle: bool,
) -> AttemptResult:
    """The attempt body: harvest -> evaluate -> route -> persist. The G2
    lifecycle paths (replay/recovery/authorization) are decided before
    this runs; `lifecycle` switches the rail persistence to incremental
    and the ending to the idempotent finalization tail."""
    request_id = request["request_id"]
    category = request["category"]
    handoff = json.loads(json.dumps(request))  # the request as issued, verbatim
    (dirs.attempt_dir / REQUEST_FILENAME).write_text(
        json.dumps(handoff, indent=2) + "\n", encoding="utf-8"
    )
    protocol_path = write_protocol(request, dirs.attempt_dir)
    generated = generate_configs(request, dirs.attempt_dir, llm)
    config_path = generated["config"]
    output_dir = dirs.attempt_dir / OUTPUT_DIRNAME

    rail: list[dict[str, Any]] = []

    def _persist(*_entry: dict[str, Any]) -> None:
        if lifecycle:
            # DBF-G2-LIFECYCLE (L4): incremental rail persistence — every
            # invocation is on disk the moment it happens. (The appended
            # entry is already in `rail`; the callback only persists.)
            lifecycle_module.write_rail(dirs.attempt_dir, rail)

    def _note(entry: dict[str, Any]) -> None:
        rail.append(entry)
        _persist()

    _note(runner.open_request(harvester, config_path, request_id))
    for invocation in runner.harvest_with_retry(
        harvester,
        config_path,
        category,
        request["limits"]["timeout_seconds"],
        request["limits"]["workers"],
        kaggle_config=generated["kaggle_config"],
        discovery_config=generated["discovery_config"],
        backoff_s=backoff_s,
        max_attempts=max_attempts,
    ):
        _note(invocation)
    harvest_invocation = rail[-1]
    harvest_exit = harvest_invocation["exit_code"]

    manifest: dict[str, Any] | None = None
    export_report: dict[str, Any] | None = None
    license_block: dict[str, Any] | None = None
    if harvest_exit == 0:
        if license_policy is None:
            # DBF-G1-POLICY: no snapshot — byte-identical behavior, ONE
            # export-check, no discovery copy, no receipt.
            _note(runner.export_check(harvester, config_path))
            manifest = _load_json(output_dir / MANIFEST_FILENAME)
            export_report = _load_json(output_dir / EXPORT_REPORT_FILENAME)
        else:
            export_report, license_block = _apply_license_policy(
                request, dirs, harvester, config_path, rail, license_policy, note=_persist
            )
            manifest = _load_json(output_dir / MANIFEST_FILENAME)

    package_ok = manifest is not None
    measured = evaluate.measure(manifest, category)
    stats = evaluate.executed_test_stats(manifest, category)
    criteria_results = evaluate.evaluate_criteria(request, measured, package_ok, stats)
    confidence = evaluate.confidence_of(criteria_results)
    mechanical, mechanical_note = evaluate.mechanical_pass(export_report if package_ok else None)
    approved, excluded = evaluate.dataset_approvals(manifest, export_report, category)

    # CA-V2-JUDGE: the ADVISORY review sits between the deterministic
    # evaluation and the routing; it reads the finalized splits, never
    # writes to the verdict, and always returns a schema-coherent dict
    # (unconfigured => D3 J1 skip; failed judge => J1 shape).
    suitability_review = judge_module.review_attempt(
        request, output_dir, judge, seed=judge_seed, caller=judge_caller
    )

    refine_proposal: dict[str, Any] | None = None
    refine_skip_reason: str | None = None
    if harvest_exit == 0 and package_ok:
        accepted = confidence >= evaluate.CONFIDENCE_GATE and mechanical
        reason = (
            f"{sum(1 for r in criteria_results if r['satisfied'])}/{len(criteria_results)} "
            f"criteria satisfied (confidence {round(confidence, 4)}); "
            f"mechanical-pass {mechanical} ({mechanical_note})"
        )
        if confidence >= evaluate.CONFIDENCE_GATE:
            outcome = "pass-to-architect"
        elif evaluate.source_exhaustion(
            evaluate.category_summary(manifest, category), measured["new_rows"]
        ):
            outcome = "exhausted"
            refine_skip_reason = _SOURCE_EXHAUSTED_SKIP
        elif dirs.attempt > refine.REFINE_MAX_ATTEMPTS:
            # CA-V2-REFINE: the CA-side attempt cap — a below-gate verdict past
            # the cap is terminal exhausted, reason naming the cap (never
            # source exhaustion), with NO proposal.
            outcome = "exhausted"
            refine_skip_reason = _cap_skip_reason(dirs.attempt)
            reason += (
                f"; below the gate at attempt {dirs.attempt}: refine attempt cap "
                f"REFINE_MAX_ATTEMPTS ({refine.REFINE_MAX_ATTEMPTS}) reached — "
                "terminal exhausted (the attempt cap, not source exhaustion)"
            )
        else:
            refine_proposal = refine.propose_refinement(request, criteria_results)
            if refine_proposal is not None:
                outcome = "refine"
                tightening = ", ".join(
                    f"{key} -> {value}"
                    for key, value in refine_proposal["proposed_shape"].items()
                )
                reason += (
                    f"; below the gate: deterministic tightening-only refine "
                    f"({tightening}); the owner approves and the caller re-invokes (D4)"
                )
            else:
                outcome = "request-more"
                refine_skip_reason = _NO_TIGHTENING_SKIP
                reason += (
                    "; below the gate: no expressible tightening (tightening-only) "
                    "— request-more"
                )
    else:
        outcome = _harvest_failure_outcome()
        accepted = False
        if harvest_exit == 2:
            reason = (
                f"harvest refused: run lock held (exit 2) after {max_attempts} "
                "bounded attempts (D5) — retry exhausted, never a verdict from exit 2"
            )
        elif harvest_exit == 0:
            reason = "harvest exited 0 but no harvest_manifest.json was produced — no package"
        else:
            reason = f"harvest failed (exit {harvest_exit}) — no package returned"

    invocation_block = {
        key: harvest_invocation[key] for key in ("argv", "exit_code", "started", "elapsed_s")
    }
    record: dict[str, Any] = {
        "request_id": request_id,
        "attempt": dirs.attempt,
        "handoff": handoff,
        "generated": generated,
        "invocation": invocation_block,
        "package": {
            "manifest": (output_dir / MANIFEST_FILENAME).as_posix(),
            # CA-V2-CARRIES (e): the harvester stages PER CATEGORY —
            # <output_dir>/<category>/staging (reference :3868, :5577, :8194;
            # live attempt confirms harvested_datasets/<cat>/staging). The old
            # <output_dir>/staging path never existed.
            "staging_dir": (output_dir / category / "staging").as_posix(),
            "export_report": (
                (output_dir / EXPORT_REPORT_FILENAME).as_posix()
                if export_report is not None
                else None
            ),
        },
        "measured": measured,
        "verdict": {
            "accepted": accepted,
            "reason": reason,
            "protocol": protocol_path.as_posix(),
            "decided_at": runner.utc_now(),
            "confidence": confidence,
            "criteria_results": criteria_results,
            "approved_datasets": approved,
        },
        "suitability_review": suitability_review,
    }
    if outcome == "refine":
        # CA-V2-REFINE: the proposal rides the record top-level, only on a
        # refine outcome — the schema's protocol rule (a record carrying
        # refine_proposal must have outcome "refine") is test/reader-side,
        # so this condition is what keeps the persisted record legal.
        record["refine_proposal"] = refine_proposal
    record["outcome"] = outcome
    validate_attempt_record(record)
    # CA-V2-REFINE (R3): the below-gate refine summary for lessons. The
    # record is the authoritative carrier; this block is the summary —
    # `reason` names why no proposal was made (cap / no expressible
    # tightening / source exhausted) and is null when one was made.
    refine_block: dict[str, Any] | None = None
    if outcome in {"refine", "request-more", "exhausted"}:
        refine_block = {
            "proposed": refine_proposal is not None,
            "rationale": refine_proposal["rationale"] if refine_proposal is not None else None,
            "reason": refine_skip_reason,
        }
    if lifecycle:
        # DBF-G2-LIFECYCLE (L5): the idempotent finalization tail — record
        # write (no seal), lessons once, final rail, terminal
        # clear-request, the exclusive seal, the atomic status update.
        lifecycle_module.finalize_attempt(
            record,
            request_dir=dirs.request_dir,
            attempt_dir=dirs.attempt_dir,
            attempt=dirs.attempt,
            payload_sha=lifecycle_module.payload_sha256(request),
            rail=rail,
            lessons_entry=_lessons_entry(
                dirs, record, request, excluded, refine_block, license_block
            ),
            harvester=harvester,
            config_path=config_path,
        )
        return AttemptResult(
            record=record,
            attempt_dir=dirs.attempt_dir,
            request_dir=dirs.request_dir,
            rail=rail,
        )
    # CA-V2-JUDGE: allow_nan=False is the last-line finiteness guard — the
    # judge score is parse-guarded (judge.parse_judgement rejects NaN/inf),
    # and the writer refuses to persist any non-finite value that reaches
    # it anyway (bounded RecordError, never a traceback).
    try:
        serialized = json.dumps(record, indent=2, allow_nan=False)
    except ValueError as exc:
        raise RecordError(
            "attempt record contains a non-finite value; refusing to serialize (allow_nan=False)"
        ) from exc
    (dirs.attempt_dir / RECORD_FILENAME).write_text(serialized + "\n", encoding="utf-8")
    _append_lessons(dirs, record, request, excluded, refine_block, license_block)

    if outcome in TERMINAL_OUTCOMES:
        rail.append(runner.clear_request(harvester, config_path, request_id))
    _write_rail(dirs.attempt_dir, rail)
    return AttemptResult(record=record, attempt_dir=dirs.attempt_dir, request_dir=dirs.request_dir, rail=rail)


def _lessons_entry(
    dirs: _Dirs,
    record: Mapping[str, Any],
    request: Mapping[str, Any],
    excluded: list[dict[str, str]],
    refine_block: Mapping[str, Any] | None = None,
    license_block: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """P9: the structured lessons entry (v1 has no feedback loop)."""
    verdict = record["verdict"]
    entry: dict[str, Any] = {
        "request_id": record["request_id"],
        "attempt": record["attempt"],
        "recorded_at": verdict["decided_at"],
        "ask": {
            "category": request["category"],
            "search_query": request["search"][0],
            "verifier": request["shape"]["verifier"],
            "criteria": [criterion["id"] for criterion in request["criteria"]],
        },
        "measured": record["measured"],
        "verdict": {
            "accepted": verdict["accepted"],
            "confidence": verdict["confidence"],
            "criteria": {result["criterion_id"]: result["satisfied"] for result in verdict["criteria_results"]},
        },
        "outcome": record["outcome"],
        "approved_datasets": verdict["approved_datasets"],
        "excluded_datasets": excluded,
    }
    if refine_block is not None:
        entry["refine"] = dict(refine_block)
    if license_block is not None:
        # DBF-G1-POLICY: the additive success-path block (P5).
        entry["license_policy"] = dict(license_block)
    return entry


def recovery_lessons_entry(record: Mapping[str, Any]) -> dict[str, Any]:
    """DBF-G2-LIFECYCLE (L5d, recovery): rebuild the lessons entry for a
    valid unsealed record deterministically from the persisted record and
    its own attempt artifacts — no re-harvest, never a duplicate."""
    request = record["handoff"]
    attempt_dir = Path(record["package"]["manifest"]).parents[1]
    dirs = _Dirs(attempt_dir=attempt_dir, request_dir=attempt_dir.parent, attempt=record["attempt"])
    output_dir = attempt_dir / OUTPUT_DIRNAME
    manifest = _load_json(output_dir / MANIFEST_FILENAME)
    export_report = _load_json(output_dir / EXPORT_REPORT_FILENAME)
    _, excluded = evaluate.dataset_approvals(manifest, export_report, request["category"])
    refine_block: dict[str, Any] | None = None
    if record["outcome"] in {"refine", "request-more", "exhausted"}:
        proposal = record.get("refine_proposal")
        reason = None
        verdict_reason = str(record["verdict"].get("reason", ""))
        if record["outcome"] == "exhausted" and "attempt cap" in verdict_reason:
            reason = _cap_skip_reason(record["attempt"])
        elif record["outcome"] == "exhausted" and "source exhausted" in verdict_reason:
            reason = _SOURCE_EXHAUSTED_SKIP
        elif record["outcome"] == "request-more":
            reason = _NO_TIGHTENING_SKIP
        refine_block = {
            "proposed": proposal is not None,
            "rationale": proposal["rationale"] if proposal is not None else None,
            "reason": reason,
        }
    license_block = None
    receipt = _load_json(attempt_dir / license_policy_module.RECEIPT_FILENAME)
    if receipt is not None:
        license_block = license_policy_module.lessons_block(receipt, attempt_dir)
    return _lessons_entry(dirs, record, request, excluded, refine_block, license_block)


def _append_lessons(
    dirs: _Dirs,
    record: Mapping[str, Any],
    request: Mapping[str, Any],
    excluded: list[dict[str, str]],
    refine_block: Mapping[str, Any] | None = None,
    license_block: Mapping[str, Any] | None = None,
) -> None:
    """P9: append the structured lessons entry at request level."""
    entry = _lessons_entry(dirs, record, request, excluded, refine_block, license_block)
    lessons_path = dirs.request_dir / LESSONS_FILENAME
    with lessons_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry) + "\n")
