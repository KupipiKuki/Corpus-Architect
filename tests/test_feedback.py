"""CA-V2-FEEDBACK tests: the read-only, reference-first lessons summarizer.

The summarizer is pure read + transform over the request-level
lessons_learned.jsonl (the loop._append_lessons shape). OFFLINE throughout:
synthetic entries only, no harvester, no LLM, no network, no files written
by the code under test. Reference-first: the Markdown footer pin keeps the
summary advisory — it never changes category selection.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from corpus_architect import cli, feedback, loop
from corpus_architect.errors import CorpusArchitectError, FeedbackError

REFERENCE_FOOTER = (
    "_Reference only — this summary does not change category selection (CA-V2-FEEDBACK)._"
)

REASON_TIGHTENING = (
    "no expressible tightening: no failed max_dup_ratio with shape.seq_len >= 2 "
    "and no swappable failed min_test_pass_rate criterion (tightening-only rule table)"
)
REASON_CAP = (
    "attempt cap: attempt 4 exceeds REFINE_MAX_ATTEMPTS (3) refine proposals; "
    "no further proposal"
)


def _entry(
    outcome: str,
    *,
    request_id: str = "REQ-2026-12-14-001",
    category: str = "python",
    confidence: Any = 0.75,
    criteria: dict[str, bool] | None = None,
    approved: list[str] | None = None,
    excluded: list[dict[str, str]] | None = None,
    refine: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """One lessons entry in the loop._append_lessons shape (partial-friendly)."""
    entry: dict[str, Any] = {
        "request_id": request_id,
        "attempt": 1,
        "recorded_at": "2026-12-14T00:00:00Z",
        "ask": {
            "category": category,
            "search_query": "Codeforces Python Submissions",
            "verifier": "python_io_exec",
            "criteria": sorted(criteria or {"C-01": True}),
        },
        "measured": {"new_rows": 200, "dup_ratio": 0.2, "providers": ["huggingface"]},
        "verdict": {
            "accepted": confidence >= 0.75,
            "confidence": confidence,
            "criteria": criteria if criteria is not None else {"C-01": True},
        },
        "outcome": outcome,
        "approved_datasets": approved if approved is not None else [],
        "excluded_datasets": excluded if excluded is not None else [],
    }
    if refine is not None:
        entry["refine"] = dict(refine)
    return entry


def _synthetic_entries() -> list[dict[str, Any]]:
    """Pass / refine (proposed) / request-more (skipped) across two categories."""
    return [
        _entry(
            "pass-to-architect",
            category="python",
            confidence=1.0,
            criteria={"C-01": True, "C-02": True},
            approved=["evanellis/Codeforces-Python-Submissions_correct", "mlfoundations/dev_processed"],
            excluded=[{"dataset_id": "ds/review", "reason": "export verdict REVIEW (owner-resolved, D1)"}],
        ),
        _entry(
            "refine",
            category="python",
            confidence=0.5,
            criteria={"C-01": True, "C-02": False},
            approved=["evanellis/Codeforces-Python-Submissions_correct"],
            excluded=[{"dataset_id": "ds/review", "reason": "export verdict REVIEW (owner-resolved, D1)"}],
            refine={"proposed": True, "rationale": "failed max_dup_ratio: halve shape.seq_len", "reason": None},
        ),
        _entry(
            "request-more",
            category="sql",
            confidence=0.25,
            criteria={"C-01": False, "C-02": False},
            refine={"proposed": False, "rationale": None, "reason": REASON_TIGHTENING},
        ),
        _entry(
            "exhausted",
            category="sql",
            confidence=0.5,
            criteria={"C-01": True, "C-02": False},
            refine={"proposed": False, "rationale": None, "reason": REASON_CAP},
        ),
    ]


def _write_lessons(
    request_dir: Path,
    entries: list[dict[str, Any]],
    malformed_lines: list[str] | None = None,
) -> Path:
    request_dir.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(entry) for entry in entries]
    lines += ["" , ""]  # blank lines must be skipped
    lines += malformed_lines or []
    path = request_dir / feedback.LESSONS_FILENAME
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _snapshot_tree(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


# --- F1: load_lessons -----------------------------------------------------------


def test_lessons_filename_pin() -> None:
    assert feedback.LESSONS_FILENAME == "lessons_learned.jsonl"
    assert feedback.LESSONS_FILENAME == loop.LESSONS_FILENAME


def test_load_skips_blank_lines(tmp_path: Path) -> None:
    _write_lessons(tmp_path, [_entry("pass-to-architect"), _entry("refine")])
    entries, malformed = feedback.load_lessons(tmp_path)
    assert [entry["outcome"] for entry in entries] == ["pass-to-architect", "refine"]
    assert malformed == 0


def test_load_counts_malformed_lines(tmp_path: Path) -> None:
    _write_lessons(
        tmp_path,
        [_entry("pass-to-architect")],
        malformed_lines=["{not json", '["a json array, not an object"]', '"a json string, not an object"'],
    )
    entries, malformed = feedback.load_lessons(tmp_path)
    assert len(entries) == 1
    assert malformed == 3


def test_load_missing_file_returns_empty(tmp_path: Path) -> None:
    assert feedback.load_lessons(tmp_path) == ([], 0)


def test_load_missing_dir_raises_feedback_error(tmp_path: Path) -> None:
    with pytest.raises(FeedbackError):
        feedback.load_lessons(tmp_path / "no-such-dir")
    file_path = tmp_path / "a-file.jsonl"
    file_path.write_text("{}", encoding="utf-8")
    with pytest.raises(FeedbackError):
        feedback.load_lessons(file_path)


def test_feedback_error_is_corpus_architect_error() -> None:
    assert issubclass(FeedbackError, CorpusArchitectError)


# --- F1: summarize_lessons -------------------------------------------------------


def test_summarize_counts_over_synthetic_corpus() -> None:
    summary = feedback.summarize_lessons(_synthetic_entries())
    assert summary["request_id"] == "REQ-2026-12-14-001"
    assert summary["attempts"] == 4
    assert summary["outcomes"] == {
        "exhausted": 1,
        "pass-to-architect": 1,
        "refine": 1,
        "request-more": 1,
    }
    assert list(summary["outcomes"]) == sorted(summary["outcomes"])
    assert summary["categories"] == {
        "python": {"attempts": 2, "outcomes": {"pass-to-architect": 1, "refine": 1}},
        "sql": {"attempts": 2, "outcomes": {"exhausted": 1, "request-more": 1}},
    }
    assert summary["criteria"] == {
        "C-01": {"satisfied": 3, "failed": 1},
        "C-02": {"satisfied": 1, "failed": 3},
    }
    assert summary["confidence"] == {"min": 0.25, "max": 1.0, "last": 0.5}
    assert summary["approved_datasets"] == [
        "evanellis/Codeforces-Python-Submissions_correct",
        "mlfoundations/dev_processed",
    ]
    assert summary["excluded"] == {"export verdict REVIEW (owner-resolved, D1)": 2}
    assert summary["refine"] == {
        "proposed": 1,
        "skipped": 2,
        "reasons": {REASON_CAP: 1, REASON_TIGHTENING: 1},
    }
    assert list(summary["refine"]["reasons"]) == sorted(summary["refine"]["reasons"])
    assert summary["malformed"] == 0


def test_summarize_malformed_passthrough() -> None:
    summary = feedback.summarize_lessons(_synthetic_entries(), malformed=3)
    assert summary["malformed"] == 3


def test_summarize_no_refine_block_is_never_invented() -> None:
    summary = feedback.summarize_lessons([_entry("pass-to-architect"), _entry("request-more")])
    assert summary["refine"] is None


def test_summarize_no_confidence_is_none() -> None:
    entry = _entry("pass-to-architect")
    del entry["verdict"]["confidence"]
    assert feedback.summarize_lessons([entry])["confidence"] is None


def test_summarize_defensive_over_partial_entries() -> None:
    summary = feedback.summarize_lessons([{}, {"verdict": "not-a-dict", "ask": None}])
    assert summary == {
        "request_id": None,
        "attempts": 2,
        "outcomes": {},
        "categories": {},
        "criteria": {},
        "confidence": None,
        "approved_datasets": [],
        "excluded": {},
        "refine": None,
        "malformed": 0,
    }


def test_summarize_first_request_id_wins() -> None:
    entries = [
        _entry("pass-to-architect", request_id="REQ-A"),
        _entry("refine", request_id="REQ-B"),
    ]
    assert feedback.summarize_lessons(entries)["request_id"] == "REQ-A"


# --- F1: renderers --------------------------------------------------------------


def test_render_markdown_deterministic_with_exact_footer() -> None:
    summary = feedback.summarize_lessons(_synthetic_entries(), malformed=1)
    first = feedback.render_markdown(summary)
    second = feedback.render_markdown(summary)
    assert first == second
    assert first.endswith(REFERENCE_FOOTER + "\n")
    lines = first.splitlines()
    assert lines[0] == "# Lessons summary — REQ-2026-12-14-001"
    assert lines[-1] == REFERENCE_FOOTER
    assert "- Attempts: 4" in lines
    assert "- Malformed lines skipped: 1" in lines
    assert "- pass-to-architect: 1" in lines
    assert "- C-01: satisfied 3, failed 1" in lines
    assert "- min: 0.25 / max: 1.0 / last: 0.5" in lines
    assert "- evanellis/Codeforces-Python-Submissions_correct" in lines
    assert "- export verdict REVIEW (owner-resolved, D1): 2" in lines
    assert "- proposed: 1" in lines
    assert f"  - {REASON_TIGHTENING}: 1" in lines


def test_render_markdown_footer_without_any_refine() -> None:
    summary = feedback.summarize_lessons([_entry("pass-to-architect")])
    rendered = feedback.render_markdown(summary)
    assert rendered.endswith(REFERENCE_FOOTER + "\n")
    assert "- (no refine blocks recorded)" in rendered


def test_render_json_round_trip() -> None:
    summary = feedback.summarize_lessons(_synthetic_entries(), malformed=2)
    rendered = feedback.render_json(summary)
    assert rendered.endswith("\n")
    assert json.loads(rendered) == summary


# --- F2/F3: the CLI lessons subcommand -------------------------------------------


def test_cli_lessons_md(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _write_lessons(tmp_path, _synthetic_entries())
    assert cli.main(["lessons", "--request-dir", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert out.startswith("# Lessons summary — REQ-2026-12-14-001\n")
    assert out.endswith(REFERENCE_FOOTER + "\n")


def test_cli_lessons_json(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _write_lessons(tmp_path, _synthetic_entries(), malformed_lines=["{oops"])
    assert cli.main(["lessons", "--request-dir", str(tmp_path), "--format", "json"]) == 0
    out = capsys.readouterr().out
    summary = json.loads(out)
    assert summary["attempts"] == 4
    assert summary["malformed"] == 1
    assert summary["refine"]["proposed"] == 1
    assert out == feedback.render_json(summary)


def test_cli_lessons_default_format_is_md(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _write_lessons(tmp_path, [_entry("pass-to-architect")])
    assert cli.main(["lessons", "--request-dir", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert out == feedback.render_markdown(
        feedback.summarize_lessons(feedback.load_lessons(tmp_path)[0], 0)
    )


def test_cli_lessons_missing_dir_exit_one_bounded_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    missing = tmp_path / "no-such-request"
    assert cli.main(["lessons", "--request-dir", str(missing)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    err_lines = captured.err.splitlines()
    assert len(err_lines) == 1
    assert err_lines[0].startswith("error: ")
    assert str(missing) in err_lines[0]
    assert "Traceback" not in captured.err


def test_cli_lessons_writes_no_files(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _write_lessons(tmp_path, _synthetic_entries(), malformed_lines=["{oops"])
    before = _snapshot_tree(tmp_path)
    for fmt in ("md", "json"):
        assert cli.main(["lessons", "--request-dir", str(tmp_path), "--format", fmt]) == 0
    capsys.readouterr()
    assert _snapshot_tree(tmp_path) == before


def test_cli_lessons_dispatches_before_load_request(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """`lessons` must not touch the request/harvester/LLM path at all."""
    def _fail(name):  # pragma: no cover - only reached on a dispatch-order fault
        raise AssertionError(f"lessons must not call {name}")

    monkeypatch.setattr("corpus_architect.cli.load_request", _fail)
    monkeypatch.setattr("corpus_architect.cli.resolve_llm", _fail)
    monkeypatch.setattr("corpus_architect.cli.run_attempt", _fail)
    _write_lessons(tmp_path, [_entry("pass-to-architect")])
    assert cli.main(["lessons", "--request-dir", str(tmp_path)]) == 0
    assert REFERENCE_FOOTER in capsys.readouterr().out
