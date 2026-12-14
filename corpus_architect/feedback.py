"""The read-only, reference-first lessons summarizer (CA-V2-FEEDBACK).

A deterministic digest over the request-level `lessons_learned.jsonl`
appended by `loop._append_lessons` (P9). REFERENCE-FIRST: the summary is
advisory input to the architect's planning — it never changes category
selection, never edits a request or record, and writes no files (the
active feedback loop is CONTRACT §9 q5-deferred). Pure read + transform:
no harvester, no LLM, no network, no schema change.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping, Sequence

from .errors import FeedbackError

LESSONS_FILENAME = "lessons_learned.jsonl"

_REFERENCE_FOOTER = (
    "_Reference only — this summary does not change category selection (CA-V2-FEEDBACK)._"
)


def load_lessons(request_dir: Path | str) -> tuple[list[dict[str, Any]], int]:
    """Read `<request_dir>/lessons_learned.jsonl` (read-only, never crashes).

    Blank lines are skipped. A non-JSON or non-object line increments the
    returned `malformed` count and is skipped. A missing lessons file is
    an empty corpus: `([], 0)`. A missing/non-directory `request_dir` is a
    bounded FeedbackError.
    """
    directory = Path(request_dir)
    if not directory.is_dir():
        raise FeedbackError(f"request dir not found: {directory}")
    lessons_path = directory / LESSONS_FILENAME
    if not lessons_path.is_file():
        return [], 0
    entries: list[dict[str, Any]] = []
    malformed = 0
    for line in lessons_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            data = json.loads(line)
        except json.JSONDecodeError:
            malformed += 1
            continue
        if not isinstance(data, dict):
            malformed += 1
            continue
        entries.append(data)
    return entries, malformed


def summarize_lessons(entries: Sequence[Mapping[str, Any]], malformed: int = 0) -> dict[str, Any]:
    """Fold lessons entries into one deterministic, defensive summary.

    Never assumes a key exists (entries are written across versions).
    `confidence` is `{min, max, last}` or None when no entry carries one;
    `refine` aggregates the entries' optional `refine` blocks and is None
    (never invented) when no entry has one.
    """
    request_id: str | None = None
    attempts = 0
    outcome_counts: dict[str, int] = {}
    category_data: dict[str, dict[str, Any]] = {}
    criteria_data: dict[str, dict[str, int]] = {}
    confidences: list[float] = []
    approved: set[str] = set()
    excluded_counts: dict[str, int] = {}
    refine_seen = False
    refine_proposed = 0
    refine_skipped = 0
    refine_reasons: dict[str, int] = {}

    for entry in entries:
        attempts += 1
        if request_id is None and isinstance(entry.get("request_id"), str) and entry["request_id"]:
            request_id = entry["request_id"]
        outcome = entry.get("outcome")
        has_outcome = isinstance(outcome, str) and bool(outcome)
        if has_outcome:
            outcome_counts[outcome] = outcome_counts.get(outcome, 0) + 1
        ask = entry.get("ask")
        category = ask.get("category") if isinstance(ask, dict) else None
        if isinstance(category, str) and category:
            bucket = category_data.setdefault(category, {"attempts": 0, "outcomes": {}})
            bucket["attempts"] += 1
            if has_outcome:
                bucket["outcomes"][outcome] = bucket["outcomes"].get(outcome, 0) + 1
        verdict = entry.get("verdict")
        if isinstance(verdict, dict):
            criteria = verdict.get("criteria")
            if isinstance(criteria, dict):
                for criterion_id, satisfied in criteria.items():
                    row = criteria_data.setdefault(criterion_id, {"satisfied": 0, "failed": 0})
                    if satisfied:
                        row["satisfied"] += 1
                    else:
                        row["failed"] += 1
            confidence = verdict.get("confidence")
            if isinstance(confidence, (int, float)) and not isinstance(confidence, bool):
                confidences.append(float(confidence))
        approved_raw = entry.get("approved_datasets")
        if isinstance(approved_raw, list):
            for dataset_id in approved_raw:
                if isinstance(dataset_id, str) and dataset_id:
                    approved.add(dataset_id)
        excluded_raw = entry.get("excluded_datasets")
        if isinstance(excluded_raw, list):
            for excluded in excluded_raw:
                if isinstance(excluded, dict) and isinstance(excluded.get("reason"), str) and excluded["reason"]:
                    excluded_counts[excluded["reason"]] = excluded_counts.get(excluded["reason"], 0) + 1
        refine_block = entry.get("refine")
        if isinstance(refine_block, dict):
            refine_seen = True
            if refine_block.get("proposed"):
                refine_proposed += 1
            else:
                refine_skipped += 1
            reason = refine_block.get("reason")
            if isinstance(reason, str) and reason:
                refine_reasons[reason] = refine_reasons.get(reason, 0) + 1

    summary: dict[str, Any] = {
        "request_id": request_id,
        "attempts": attempts,
        "outcomes": dict(sorted(outcome_counts.items())),
        "categories": {
            category: {
                "attempts": data["attempts"],
                "outcomes": dict(sorted(data["outcomes"].items())),
            }
            for category, data in sorted(category_data.items())
        },
        "criteria": {
            criterion_id: {"satisfied": row["satisfied"], "failed": row["failed"]}
            for criterion_id, row in sorted(criteria_data.items())
        },
        "confidence": (
            {"min": min(confidences), "max": max(confidences), "last": confidences[-1]}
            if confidences
            else None
        ),
        "approved_datasets": sorted(approved),
        "excluded": dict(sorted(excluded_counts.items())),
        "refine": (
            {
                "proposed": refine_proposed,
                "skipped": refine_skipped,
                "reasons": dict(sorted(refine_reasons.items())),
            }
            if refine_seen
            else None
        ),
        "malformed": malformed,
    }
    return summary


def render_markdown(summary: Mapping[str, Any]) -> str:
    """Deterministic Markdown rendering of a lessons summary.

    Reference-first: always ends with the exact reference-only footer.
    """
    request_id = summary.get("request_id")
    title = request_id if isinstance(request_id, str) and request_id else "(unknown request)"
    lines: list[str] = [
        f"# Lessons summary — {title}",
        "",
        "Deterministic digest of `lessons_learned.jsonl`. Advisory input to the",
        "architect's planning; it is never an automatic category selector.",
        "",
        f"- Attempts: {summary.get('attempts', 0)}",
    ]
    malformed = summary.get("malformed", 0)
    if malformed:
        lines.append(f"- Malformed lines skipped: {malformed}")
    lines += [
        "",
        "## Outcomes",
        "",
    ]
    outcomes = summary.get("outcomes") or {}
    for outcome, count in outcomes.items():
        lines.append(f"- {outcome}: {count}")
    if not outcomes:
        lines.append("- (none)")
    lines += [
        "",
        "## Categories",
        "",
    ]
    categories = summary.get("categories") or {}
    for category, data in categories.items():
        inner = ", ".join(f"{outcome}: {count}" for outcome, count in (data.get("outcomes") or {}).items())
        outcome_note = f" — {inner}" if inner else ""
        lines.append(f"- {category}: {data.get('attempts', 0)} attempt(s){outcome_note}")
    if not categories:
        lines.append("- (none)")
    lines += [
        "",
        "## Criteria",
        "",
    ]
    criteria = summary.get("criteria") or {}
    for criterion_id, counts in criteria.items():
        lines.append(
            f"- {criterion_id}: satisfied {counts.get('satisfied', 0)}, failed {counts.get('failed', 0)}"
        )
    if not criteria:
        lines.append("- (none)")
    lines += [
        "",
        "## Confidence",
        "",
    ]
    confidence = summary.get("confidence")
    if confidence is None:
        lines.append("- (no confidence recorded)")
    else:
        lines.append(
            f"- min: {confidence.get('min')} / max: {confidence.get('max')} / "
            f"last: {confidence.get('last')}"
        )
    lines += [
        "",
        "## Approved datasets",
        "",
    ]
    approved = summary.get("approved_datasets") or []
    for dataset_id in approved:
        lines.append(f"- {dataset_id}")
    if not approved:
        lines.append("- (none)")
    lines += [
        "",
        "## Exclusions",
        "",
    ]
    excluded = summary.get("excluded") or {}
    for reason, count in excluded.items():
        lines.append(f"- {reason}: {count}")
    if not excluded:
        lines.append("- (none)")
    lines += [
        "",
        "## Refine",
        "",
    ]
    refine = summary.get("refine")
    if refine is None:
        lines.append("- (no refine blocks recorded)")
    else:
        lines.append(f"- proposed: {refine.get('proposed', 0)}")
        lines.append(f"- skipped: {refine.get('skipped', 0)}")
        reasons = refine.get("reasons") or {}
        if reasons:
            lines.append("- reasons:")
            for reason, count in reasons.items():
                lines.append(f"  - {reason}: {count}")
    lines += [
        "",
        _REFERENCE_FOOTER,
    ]
    return "\n".join(lines) + "\n"


def render_json(summary: Mapping[str, Any]) -> str:
    """Deterministic JSON rendering of a lessons summary (sorted keys)."""
    return json.dumps(summary, indent=2, sort_keys=True, allow_nan=False) + "\n"
