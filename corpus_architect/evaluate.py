"""Collect + measure + evaluate + route (P6, P7, P8) — pure over the package.

Everything here reads the return package (manifest + export gate report)
and the request; nothing touches the harvester. The rules implemented are
docs/HARVEST_HANDOFF.md section 4.1: rule (a) one result per declared
criterion exactly once, rule (b) confidence = satisfied/declared, rule (c)
a min_test_pass_rate criterion NEVER silently passes (unsatisfied with
evidence naming the unavailable verifier), rule (d) gate routing, design
D1 approvals and D6 mechanical-pass.
"""

from __future__ import annotations

import re
from typing import Any, Mapping

# Owner gate (CONTRACT.md 9b/9d) — an owner rule, not a request field.
CONFIDENCE_GATE = 0.75

# The harvester's qualified_dataset_key spelling (attempt_record schema).
APPROVED_ID_RE = re.compile(r"^([a-z0-9][a-z0-9-]*:)?[^/\s]+/[^/\s]+$")

# Mirror of the harvester's QUALIFIED_KEY_PROVIDERS (read-only reference
# :7620) and HF_PROVIDER: HF ids are stored RAW, every other provider mints
# "<provider>:<id>". CA-V2-CARRIES (a): measure derives per-dataset provider
# provenance with these semantics (the wrapper never imports the harvester).
_QUALIFIED_KEY_PROVIDERS = frozenset({"kaggle"})
_HF_PROVIDER = "huggingface"

# EXEC-1B stats keys read from per-dataset executed_test_stats
# (harvester reference :3299-3311; the io_exec verifier's measurements).
_IO_EXEC_VERIFIER = "python_io_exec"


def category_summary(manifest: Mapping[str, Any] | None, category: str) -> dict[str, Any] | None:
    """The manifest's per-category summary entry (the `categories` list)."""
    if manifest is None:
        return None
    for entry in manifest.get("categories", []):
        if isinstance(entry, dict) and entry.get("category") == category:
            return entry
    return None


def _as_int(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        return 0
    return max(value, 0)


def provider_of_dataset_id(dataset_id: str) -> str:
    """Mirror of the harvester's provider_of_dataset_id (reference :7623).

    Rule: text before the FIRST ':' naming a qualified provider (today:
    "kaggle:..." -> "kaggle") -> that provider; EVERYTHING else ->
    "huggingface" (HF ids are stored raw, so a colon string that names no
    qualified provider, and colon-free ids, are the HF identity).
    """
    prefix, sep, _rest = str(dataset_id).partition(":")
    if sep and prefix in _QUALIFIED_KEY_PROVIDERS:
        return prefix
    return _HF_PROVIDER


def measure(manifest: Mapping[str, Any] | None, category: str) -> dict[str, Any]:
    """P6: counters from the manifest (evidence, not judgement).

    CA-V2-CARRIES (a): providers are the dataset-id provenance of this
    category's per-dataset entries (the dataset-id IS the source spelling —
    HF sidecars carry no provider key) UNION the nonzero duplicate_sources
    keys, so a provider with no skipped duplicates still appears.
    """
    summary = category_summary(manifest, category) or {}
    new_rows = _as_int(summary.get("train_rows")) + _as_int(summary.get("eval_rows"))
    duplicates = _as_int(summary.get("duplicates_skipped"))
    denominator = duplicates + new_rows
    dup_ratio = (duplicates / denominator) if denominator else None
    providers = {
        provider_of_dataset_id(entry["dataset_id"])
        for entry in ((manifest or {}).get("datasets") or [])
        if isinstance(entry, dict) and entry.get("category") == category and entry.get("dataset_id")
    }
    providers |= {
        str(provider)
        for provider, count in (summary.get("duplicate_sources") or {}).items()
        if _as_int(count) > 0
    }
    return {"new_rows": new_rows, "dup_ratio": dup_ratio, "providers": sorted(providers)}


def executed_test_stats(manifest: Mapping[str, Any] | None, category: str) -> tuple[int, int] | None:
    """Package (records_attempted, records_passed) over this category's
    per-dataset executed_test_stats; None when no stats were recorded."""
    if manifest is None:
        return None
    attempted = 0
    passed = 0
    seen = False
    for entry in manifest.get("datasets", []):
        if not isinstance(entry, dict) or entry.get("category") != category:
            continue
        stats = entry.get("executed_test_stats")
        if isinstance(stats, dict):
            seen = True
            attempted += _as_int(stats.get("records_attempted"))
            passed += _as_int(stats.get("records_passed"))
    if not seen or attempted <= 0:
        return None
    return attempted, passed


def evaluate_criteria(
    request: Mapping[str, Any],
    measured: Mapping[str, Any],
    criteria_results_available: bool,
    stats: tuple[int, int] | None,
) -> list[dict[str, Any]]:
    """P7: one result per declared criterion, exactly once (rule a).

    `criteria_results_available` is False when the attempt produced no
    manifest (harvest failed): every criterion is then unsatisfied with
    no-package evidence — rule (c) never silently passes.
    """
    verifier = request["shape"]["verifier"]
    results: list[dict[str, Any]] = []
    for criterion in request["criteria"]:
        check = criterion["check"]
        check_type = check["type"]
        if not criteria_results_available:
            results.append(
                {
                    "criterion_id": criterion["id"],
                    "satisfied": False,
                    "evidence": (
                        "no package returned (the harvest did not complete); criterion not "
                        "measurable — never silently passes (§4.1c)"
                    ),
                }
            )
            continue
        if check_type == "min_new_rows":
            value = check["value"]
            new_rows = int(measured["new_rows"])
            satisfied = new_rows >= value
            evidence = f"manifest: new_rows {new_rows} {'>=' if satisfied else '<'} {value}"
        elif check_type == "max_dup_ratio":
            value = check["value"]
            ratio = measured["dup_ratio"]
            if ratio is None:
                satisfied = False
                evidence = (
                    f"manifest: dup_ratio unavailable (duplicates_skipped + new_rows = 0) "
                    f"vs bar {value}"
                )
            else:
                satisfied = ratio <= value
                evidence = f"manifest: dup_ratio {round(ratio, 4)} {'<=' if satisfied else '>'} {value}"
        elif check_type == "require_providers":
            providers = list(measured["providers"])
            missing = [p for p in check["providers"] if p not in providers]
            satisfied = not missing
            evidence = (
                f"manifest: providers from dataset-id provenance + duplicate_sources {providers}; "
                f"required {list(check['providers'])} missing {missing if missing else 'none'}"
            )
        elif check_type == "min_test_pass_rate":
            value = check["value"]
            if verifier != _IO_EXEC_VERIFIER:
                satisfied = False
                evidence = (
                    f"test-execution verifier unavailable: shape.verifier is {verifier}, not "
                    f"{_IO_EXEC_VERIFIER} (the EXEC-1 executor); never silently passes (§4.1c)"
                )
            elif stats is None:
                satisfied = False
                evidence = (
                    f"executed_test_stats absent: the {_IO_EXEC_VERIFIER} verifier (EXEC-1) "
                    "produced no records_attempted/records_passed figures; never silently passes (§4.1c)"
                )
            else:
                attempted, passed = stats
                rate = passed / attempted
                satisfied = rate >= value
                evidence = (
                    f"manifest executed_test_stats: {passed}/{attempted} "
                    f"records_passed/records_attempted = {round(rate, 4)} "
                    f"{'>=' if satisfied else '<'} {value}"
                )
        else:  # the schema closes the four check shapes; stay loud on drift
            raise ValueError(f"unknown criterion check type: {check_type!r}")
        results.append(
            {"criterion_id": criterion["id"], "satisfied": bool(satisfied), "evidence": evidence}
        )
    return results


def confidence_of(criteria_results: list[dict[str, Any]]) -> float:
    """P7 rule (b): satisfied / declared."""
    if not criteria_results:
        return 0.0
    return sum(1 for result in criteria_results if result["satisfied"]) / len(criteria_results)


def mechanical_pass(export_report: Mapping[str, Any] | None) -> tuple[bool, str]:
    """P8/D6: no BLOCKED contributor and no view failures in the export gate.

    REVIEW is owner-resolved, not a mechanical failure (design D6). A
    missing report cannot clear mechanical-pass (CONTRACT.md §3: this
    layer never accepts what the export gate refused).

    CA-V2-CARRIES (b): ONE view-failure source. The harvester composes the
    top-level view_failures_total FROM the per-category lists (reference
    :10981-10983), so reading both double-counts the same failures; the
    top-level total is trusted when present, else the lists are summed.
    """
    if export_report is None:
        return False, "export_gate_report.json was not produced"
    blocked = 0
    review = 0
    total = export_report.get("view_failures_total")
    if isinstance(total, int) and not isinstance(total, bool):
        view_failures = max(total, 0)
    else:
        view_failures = sum(
            len(cat_report.get("view_failures") or [])
            for cat_report in (export_report.get("categories") or {}).values()
            if isinstance(cat_report, dict)
        )
    for cat_report in (export_report.get("categories") or {}).values():
        if not isinstance(cat_report, dict):
            continue
        for contributor in cat_report.get("contributors") or []:
            verdict = str(contributor.get("verdict", ""))
            if verdict == "BLOCKED":
                blocked += 1
            elif verdict != "ALLOWED":
                review += 1
    passed = blocked == 0 and view_failures == 0
    note = (
        f"export gate: {blocked} BLOCKED contributor(s), {review} REVIEW, "
        f"{view_failures} view failure(s)"
    )
    return passed, note


def _contributor_verdicts(export_report: Mapping[str, Any] | None, category: str) -> dict[str, set[str]]:
    verdicts: dict[str, set[str]] = {}
    if export_report is None:
        return verdicts
    cat_report = (export_report.get("categories") or {}).get(category) or {}
    for contributor in cat_report.get("contributors") or []:
        dataset_id = str(contributor.get("dataset_id", ""))
        verdicts.setdefault(dataset_id, set()).add(str(contributor.get("verdict", "")))
    return verdicts


def dataset_approvals(
    manifest: Mapping[str, Any] | None,
    export_report: Mapping[str, Any] | None,
    category: str,
) -> tuple[list[str], list[dict[str, str]]]:
    """P8/D1: approved = HARVESTED, records_saved > 0, export verdict ALLOWED.

    REVIEW/BLOCKED (and otherwise unapprovable package) datasets are
    excluded and surfaced for the owner. Returns (approved_ids,
    excluded_records with reasons).
    """
    approved: list[str] = []
    excluded: list[dict[str, str]] = []
    if manifest is None:
        return approved, excluded
    verdicts = _contributor_verdicts(export_report, category)
    for entry in manifest.get("datasets", []):
        if not isinstance(entry, dict) or entry.get("category") != category:
            continue
        dataset_id = str(entry.get("dataset_id", ""))
        status = str(entry.get("status", ""))
        saved = _as_int(entry.get("records_saved"))
        contributor = verdicts.get(dataset_id, set())
        if status != "HARVESTED" or saved <= 0:
            continue  # not a candidate: nothing surfaced, nothing approved
        if "BLOCKED" in contributor:
            excluded.append({"dataset_id": dataset_id, "reason": "export verdict BLOCKED"})
        elif "REVIEW" in contributor:
            excluded.append({"dataset_id": dataset_id, "reason": "export verdict REVIEW (owner-resolved, D1)"})
        elif "ALLOWED" not in contributor:
            excluded.append({"dataset_id": dataset_id, "reason": "no ALLOWED export contributor"})
        elif APPROVED_ID_RE.fullmatch(dataset_id) is None:
            excluded.append({"dataset_id": dataset_id, "reason": "id is not the qualified_dataset_key spelling"})
        else:
            approved.append(dataset_id)
    return approved, excluded


def source_exhaustion(summary: Mapping[str, Any] | None, new_rows: int) -> bool:
    """P8: the manifest reports exhaustion — yield/error_exhausted datasets
    and no new rows (only consulted below the gate)."""
    if summary is None or new_rows != 0:
        return False
    return _as_int(summary.get("yield_exhausted")) + _as_int(summary.get("error_exhausted")) > 0
