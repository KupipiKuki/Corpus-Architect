"""CA-V2-JUDGE tests: the ADVISORY suitability judge (design option C).

OFFLINE throughout — no network, no real judge endpoint. Every caller is an
injected fake (a plain function or a recorder); `judge.http_judge_caller`
is never pointed at a socket here. The judge is advisory: the J1 failure
shape (assessed:false, judge_model:null, score:null, EXACTLY one
judge_error aspect) is pinned for every failure mode, and the
writer-invariant "exactly one aspect" is asserted on every unassessed
review the builder can produce.
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import pytest
import yaml

from corpus_architect import judge
from corpus_architect.errors import (
    CorpusArchitectError,
    JudgeConfigError,
    JudgeResponseError,
)

# --------------------------------------------------------------------- helpers


def _row(dataset_id: str, sha: str, n: int = 0) -> dict:
    return {
        "domain": "python",
        "header": f"header {n}",
        "full_code": f"print({n})",
        "unit_tests": [],
        "source_dataset": dataset_id,
        "sha": sha,
        "harvested_at": "2026-12-14T00:00:00Z",
    }


def _request(intent="python practice problems", criteria=None):
    return {
        "request_id": "REQ-2026-12-14-001",
        "intent": intent,
        "category": "python-exercises",
        "criteria": criteria
        or [
            {"id": "C-01", "description": "enough new rows", "check": {"type": "min_new_rows", "value": 200}},
            {"id": "C-02", "description": "low duplication", "check": {"type": "max_dup_ratio", "value": 0.5}},
        ],
    }


def _write_splits(root: Path, train_rows, eval_rows, category="python-exercises"):
    category_dir = root / category
    category_dir.mkdir(parents=True, exist_ok=True)
    for split, rows in (("train", train_rows), ("eval", eval_rows)):
        lines = [json.dumps(row) for row in rows]
        (category_dir / f"{split}.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _assert_j1_shape(review, evidence_marker=None):
    """The J1 invariant: null model/score and EXACTLY one judge_error aspect."""
    assert review["assessed"] is False
    assert review["judge_model"] is None
    assert review["score"] is None
    assert review["sampled"] == []
    assert isinstance(review["reviewed_at"], str) and review["reviewed_at"]
    aspects = review["aspects"]
    assert isinstance(aspects, list) and len(aspects) == 1
    assert aspects[0]["name"] == "judge_error"
    assert aspects[0]["assessment"] == "not assessed"
    assert isinstance(aspects[0]["evidence"], str) and aspects[0]["evidence"]
    if evidence_marker is not None:
        assert evidence_marker in aspects[0]["evidence"]


def _recording_caller(payload: str):
    """A fake judge caller that records its invocation and returns a payload."""
    calls: list[dict] = []

    def caller(cfg, messages):
        calls.append({"config": dict(cfg), "messages": copy.deepcopy(messages)})
        return payload

    return caller, calls


def _exploding_caller():
    def caller(cfg, messages):
        raise RuntimeError("judge endpoint exploded")

    return caller


_VALID_PAYLOAD = json.dumps(
    {
        "score": 0.75,
        "aspects": [
            {
                "name": "relevance",
                "assessment": "partially on-intent",
                "evidence": "2 of 5 rows match the intent",
            }
        ],
    }
)


# ------------------------------------------- J1 (D3): judge config resolution


def test_resolve_judge_unconfigured_returns_none(tmp_path: Path) -> None:
    assert judge.resolve_judge(None, env={}) is None


def test_resolve_judge_api_key_env_alone_is_unconfigured(tmp_path: Path) -> None:
    # an api key without model+base_url configures nothing (D3)
    assert judge.resolve_judge(None, env={"CA_JUDGE_API_KEY": "k"}) is None


def test_resolve_judge_file_only(tmp_path: Path) -> None:
    path = tmp_path / "judge.yaml"
    path.write_text(
        yaml.safe_dump({"model": "jm", "base_url": "http://judge:7/v1", "api_key": "jk"}),
        encoding="utf-8",
    )
    assert judge.resolve_judge(path, env={}) == {
        "model": "jm", "base_url": "http://judge:7/v1", "api_key": "jk",
    }


def test_resolve_judge_env_only() -> None:
    env = {"CA_JUDGE_MODEL": "jm", "CA_JUDGE_BASE_URL": "http://judge:7/v1", "CA_JUDGE_API_KEY": "jk"}
    assert judge.resolve_judge(None, env=env) == {
        "model": "jm", "base_url": "http://judge:7/v1", "api_key": "jk",
    }


def test_resolve_judge_file_wins_per_key(tmp_path: Path) -> None:
    path = tmp_path / "judge.yaml"
    path.write_text(yaml.safe_dump({"model": "file-m", "api_key": "file-k"}), encoding="utf-8")
    env = {"CA_JUDGE_MODEL": "env-m", "CA_JUDGE_BASE_URL": "http://env:7/v1", "CA_JUDGE_API_KEY": "env-k"}
    assert judge.resolve_judge(path, env=env) == {
        "model": "file-m", "base_url": "http://env:7/v1", "api_key": "file-k",
    }


def test_resolve_judge_unknown_key_rejected(tmp_path: Path) -> None:
    path = tmp_path / "judge.yaml"
    path.write_text(yaml.safe_dump({"model": "m", "base_url": "u", "temperature": 0}), encoding="utf-8")
    with pytest.raises(JudgeConfigError, match="unknown"):
        judge.resolve_judge(path, env={})


def test_resolve_judge_non_string_value_rejected(tmp_path: Path) -> None:
    path = tmp_path / "judge.yaml"
    path.write_text(yaml.safe_dump({"model": 7, "base_url": "u"}), encoding="utf-8")
    with pytest.raises(JudgeConfigError, match="must be a string"):
        judge.resolve_judge(path, env={})


def test_resolve_judge_partial_model_without_base_url_raises() -> None:
    with pytest.raises(JudgeConfigError, match="partial"):
        judge.resolve_judge(None, env={"CA_JUDGE_MODEL": "m"})


def test_resolve_judge_partial_base_url_without_model_raises() -> None:
    with pytest.raises(JudgeConfigError, match="partial"):
        judge.resolve_judge(None, env={"CA_JUDGE_BASE_URL": "http://judge:7/v1"})


def test_resolve_judge_partial_file_without_base_url_raises(tmp_path: Path) -> None:
    path = tmp_path / "judge.yaml"
    path.write_text(yaml.safe_dump({"model": "m"}), encoding="utf-8")
    with pytest.raises(JudgeConfigError, match="base_url"):
        judge.resolve_judge(path, env={})


def test_resolve_judge_api_key_may_be_empty(tmp_path: Path) -> None:
    path = tmp_path / "judge.yaml"
    path.write_text(yaml.safe_dump({"model": "m", "base_url": "u", "api_key": ""}), encoding="utf-8")
    assert judge.resolve_judge(path, env={}) == {"model": "m", "base_url": "u", "api_key": ""}


def test_resolve_judge_unreadable_file_raises(tmp_path: Path) -> None:
    with pytest.raises(JudgeConfigError, match="could not be read"):
        judge.resolve_judge(tmp_path / "missing.yaml", env={})


# --------------------------------------- J2: asymmetric verification


def _llm():
    return {"model": "harvest-m", "base_url": "http://harvest:9/v1", "api_key": "k"}


def test_assert_distinct_endpoint_identical_pair_raises() -> None:
    judge_cfg = {"model": "harvest-m", "base_url": "http://harvest:9/v1", "api_key": "other"}
    with pytest.raises(JudgeConfigError, match="asymmetric verification"):
        judge.assert_distinct_endpoint(judge_cfg, _llm())


def test_assert_distinct_endpoint_trailing_slash_normalised() -> None:
    judge_cfg = {"model": "harvest-m", "base_url": "http://harvest:9/v1/", "api_key": ""}
    with pytest.raises(JudgeConfigError, match="harvest:9"):
        judge.assert_distinct_endpoint(judge_cfg, _llm())


def test_assert_distinct_endpoint_different_model_same_base_url_passes() -> None:
    judge_cfg = {"model": "judge-m", "base_url": "http://harvest:9/v1", "api_key": ""}
    assert judge.assert_distinct_endpoint(judge_cfg, _llm()) is None


def test_assert_distinct_endpoint_different_base_url_passes() -> None:
    judge_cfg = {"model": "harvest-m", "base_url": "http://judge:7/v1", "api_key": ""}
    assert judge.assert_distinct_endpoint(judge_cfg, _llm()) is None


def test_assert_distinct_endpoint_none_judge_passes() -> None:
    assert judge.assert_distinct_endpoint(None, _llm()) is None


# ------------------------- J3 (D1): deterministic stratified sampling


def test_load_split_rows_reads_both_splits_and_skips_blanks(tmp_path: Path) -> None:
    train = [_row("org/a", "s1"), _row("org/b", "s2")]
    eval_ = [_row("org/c", "s3")]
    _write_splits(tmp_path, train, eval_)
    assert judge.load_split_rows(tmp_path, "python-exercises") == (train, eval_)


def test_load_split_rows_missing_file_yields_empty(tmp_path: Path) -> None:
    (tmp_path / "python-exercises").mkdir(parents=True)
    assert judge.load_split_rows(tmp_path, "python-exercises") == ([], [])


def test_load_split_rows_blank_lines_skipped(tmp_path: Path) -> None:
    category_dir = tmp_path / "python-exercises"
    category_dir.mkdir(parents=True)
    (category_dir / "train.jsonl").write_text(
        "\n\n" + json.dumps(_row("org/a", "s1")) + "\n   \n", encoding="utf-8"
    )
    (category_dir / "eval.jsonl").write_text("", encoding="utf-8")
    train_rows, eval_rows = judge.load_split_rows(tmp_path, "python-exercises")
    assert train_rows == [_row("org/a", "s1")]
    assert eval_rows == []


def test_load_split_rows_non_object_line_is_bounded_error(tmp_path: Path) -> None:
    category_dir = tmp_path / "python-exercises"
    category_dir.mkdir(parents=True)
    (category_dir / "train.jsonl").write_text('[1, 2, 3]\n', encoding="utf-8")
    with pytest.raises(CorpusArchitectError, match="not a JSON object"):
        judge.load_split_rows(tmp_path, "python-exercises")


def test_load_split_rows_invalid_json_line_is_bounded_error(tmp_path: Path) -> None:
    category_dir = tmp_path / "python-exercises"
    category_dir.mkdir(parents=True)
    (category_dir / "eval.jsonl").write_text('{"broken": \n', encoding="utf-8")
    with pytest.raises(CorpusArchitectError, match="not valid JSON"):
        judge.load_split_rows(tmp_path, "python-exercises")


def _ample_pools():
    train = [_row(f"org/t{i}", f"rev-{i}", i) for i in range(10)]
    eval_ = [_row(f"org/e{i}", f"rev-{i}", i) for i in range(10)]
    return train, eval_


def test_sample_records_exactly_3_train_2_eval() -> None:
    train, eval_ = _ample_pools()
    chosen = judge.sample_records(train, eval_)
    assert [entry["split"] for entry in chosen] == ["train", "train", "train", "eval", "eval"]


def test_sample_records_short_pools_take_min_and_never_pad() -> None:
    train = [_row(f"org/t{i}", f"rev-{i}", i) for i in range(2)]
    eval_ = [_row("org/e0", "rev-0", 0)]
    chosen = judge.sample_records(train, eval_)
    assert [entry["split"] for entry in chosen] == ["train", "train", "eval"]
    assert all(entry["row"] in train for entry in chosen if entry["split"] == "train")
    assert all(entry["row"] in eval_ for entry in chosen if entry["split"] == "eval")


def test_sample_records_empty_pools_yield_nothing() -> None:
    assert judge.sample_records([], []) == []


def test_sample_records_same_seed_identical_selection() -> None:
    train, eval_ = _ample_pools()
    first = judge.sample_records(train, eval_, seed=0)
    second = judge.sample_records(train, eval_, seed=0)
    assert first == second
    # "equal" must mean the same rows by value, not just count
    assert [entry["row"]["source_dataset"] for entry in first] == [
        entry["row"]["source_dataset"] for entry in second
    ]


def test_sample_records_seed_changes_selection() -> None:
    # the pinned fixture: seed 0 picks train lines 4,5,1 + eval 0,3;
    # seed 1 picks train 3,1,2 + eval 3,0 — a different selection.
    train, eval_ = _ample_pools()
    zero = judge.sample_records(train, eval_, seed=0)
    one = judge.sample_records(train, eval_, seed=1)
    assert zero != one


def test_sample_records_chosen_rows_are_pool_members() -> None:
    train, eval_ = _ample_pools()
    chosen = judge.sample_records(train, eval_, seed=0)
    for entry in chosen:
        pool = train if entry["split"] == "train" else eval_
        assert entry["row"] in pool


def test_sample_records_pinned_indices_match_documented_rank() -> None:
    # small fixture, pinned EXACT line indices for seed 0: train lines
    # (0-based) 4, 5, 1; eval lines 0, 3 — the documented rank key
    # sha256(f"{seed}\x00{split}\x00{index}\x00{source_dataset}\x00{sha}").
    train = [_row(f"org/t{i}", f"rev-{i}", i) for i in range(6)]
    eval_ = [_row(f"org/e{i}", f"rev-{i}", i) for i in range(4)]
    chosen = judge.sample_records(train, eval_, seed=0)
    assert [entry["row"]["source_dataset"] for entry in chosen] == [
        "org/t4", "org/t5", "org/t1", "org/e0", "org/e3",
    ]
    # the pin is not circular: recompute the documented rank independently
    # and check the chosen entries are exactly the lowest-digest rows.
    def digest(split, index, row):
        key = f"{0}\x00{split}\x00{index}\x00{row['source_dataset']}\x00{row['sha']}"
        return hashlib.sha256(key.encode("utf-8")).hexdigest()

    for split, pool, taken in (("train", train, chosen[:3]), ("eval", eval_, chosen[3:])):
        ranked = sorted(digest(split, i, row) for i, row in enumerate(pool))
        taken_digests = [digest(split, pool.index(entry["row"]), entry["row"]) for entry in taken]
        assert taken_digests == ranked[: len(taken)]


def test_sample_records_rank_uses_index_tiebreak() -> None:
    # same dataset sha for every row: the 0-based line index still ranks
    # the pool deterministically (the sha alone could not).
    train = [_row("org/same", "same-sha", i) for i in range(5)]
    eval_ = [_row("org/same", "same-sha", i) for i in range(5)]
    chosen = judge.sample_records(train, eval_, seed=0)
    assert len(chosen) == 5
    assert judge.sample_records(train, eval_, seed=0) == chosen


def test_sampled_dataset_ids_sorted_unique() -> None:
    chosen = [
        {"split": "train", "row": _row("org/b", "s")},
        {"split": "eval", "row": _row("org/a", "s")},
        {"split": "train", "row": _row("org/b", "s2")},
    ]
    assert judge.sampled_dataset_ids(chosen) == ["org/a", "org/b"]


def test_sampled_dataset_ids_skips_rows_without_dataset_id() -> None:
    chosen = [{"split": "train", "row": {"sha": "s"}}, {"split": "train", "row": _row("org/a", "s")}]
    assert judge.sampled_dataset_ids(chosen) == ["org/a"]


# --------------------------------------------- J4: prompt + strict parse


def test_parse_judgement_valid_payload() -> None:
    parsed = judge.parse_judgement(_VALID_PAYLOAD)
    assert parsed["score"] == 0.75
    assert parsed["aspects"] == [
        {"name": "relevance", "assessment": "partially on-intent", "evidence": "2 of 5 rows match the intent"}
    ]


def test_parse_judgement_integer_score_accepted() -> None:
    parsed = judge.parse_judgement('{"score": 1, "aspects": [{"name": "a", "assessment": "b", "evidence": "c"}]}')
    assert parsed["score"] == 1.0 and isinstance(parsed["score"], float)


def test_parse_judgement_extra_top_level_keys_ignored() -> None:
    text = json.dumps({
        "score": 0.5,
        "aspects": [{"name": "a", "assessment": "b", "evidence": "c"}],
        "model": "extra", "usage": {"tokens": 1},
    })
    assert judge.parse_judgement(text)["score"] == 0.5


@pytest.mark.parametrize("text", ["[]", '"a string"', "not json at all", ""])
def test_parse_judgement_rejects_non_object(text: str) -> None:
    with pytest.raises(JudgeResponseError):
        judge.parse_judgement(text)


@pytest.mark.parametrize("payload", [{"aspects": []}, {"score": None, "aspects": []}])
def test_parse_judgement_rejects_missing_or_null_score(payload: dict) -> None:
    with pytest.raises(JudgeResponseError, match="score"):
        judge.parse_judgement(json.dumps(payload))


def test_parse_judgement_rejects_bool_score() -> None:
    text = '{"score": true, "aspects": [{"name": "a", "assessment": "b", "evidence": "c"}]}'
    with pytest.raises(JudgeResponseError, match="must be a number"):
        judge.parse_judgement(text)


def test_parse_judgement_rejects_string_score() -> None:
    text = '{"score": "0.5", "aspects": [{"name": "a", "assessment": "b", "evidence": "c"}]}'
    with pytest.raises(JudgeResponseError, match="must be a number"):
        judge.parse_judgement(text)


@pytest.mark.parametrize("literal", ["NaN", "Infinity", "-Infinity"])
def test_parse_judgement_rejects_non_finite_score(literal: str) -> None:
    # Python json.loads ACCEPTS the bare NaN/Infinity literals — the finite
    # guard must reject what the parser lets through (the schema cannot).
    text = f'{{"score": {literal}, "aspects": [{{"name": "a", "assessment": "b", "evidence": "c"}}]}}'
    with pytest.raises(JudgeResponseError, match="finite"):
        judge.parse_judgement(text)


@pytest.mark.parametrize("score", [-0.01, 1.01, 42])
def test_parse_judgement_rejects_out_of_range_score(score: float) -> None:
    text = json.dumps({"score": score, "aspects": [{"name": "a", "assessment": "b", "evidence": "c"}]})
    with pytest.raises(JudgeResponseError, match="0,1"):
        judge.parse_judgement(text)


@pytest.mark.parametrize(
    "aspects",
    [[], "nope", {"name": "a"}, [{"name": "a", "assessment": "b"}],
     [{"name": "a", "assessment": "b", "evidence": "c"}, "mixed"]],
)
def test_parse_judgement_rejects_bad_aspects(aspects) -> None:
    text = json.dumps({"score": 0.5, "aspects": aspects})
    with pytest.raises(JudgeResponseError, match="aspects|aspect"):
        judge.parse_judgement(text)


def test_parse_judgement_rejects_aspect_with_empty_and_nonstring_fields() -> None:
    for aspect in (
        {"name": "", "assessment": "b", "evidence": "c"},
        {"name": "a", "assessment": "  ", "evidence": "c"},
        {"name": "a", "assessment": "b", "evidence": 7},
        {"assessment": "b", "evidence": "c"},
    ):
        with pytest.raises(JudgeResponseError, match="aspect 0"):
            judge.parse_judgement(json.dumps({"score": 0.5, "aspects": [aspect]}))


def test_parse_judgement_rejects_aspect_extra_keys() -> None:
    # the record schema pins aspects additionalProperties:false — a
    # verbose judge must not smuggle keys into the persisted record.
    aspect = {"name": "a", "assessment": "b", "evidence": "c", "severity": "high"}
    with pytest.raises(JudgeResponseError, match="unknown key"):
        judge.parse_judgement(json.dumps({"score": 0.5, "aspects": [aspect]}))


def test_build_messages_carries_intent_criteria_and_rows() -> None:
    request = _request(intent="integer division drills")
    chosen = [
        {"split": "train", "row": _row("org/a", "s1", 1)},
        {"split": "eval", "row": _row("org/b", "s2", 2)},
    ]
    messages = judge.build_messages(request, chosen)
    assert [message["role"] for message in messages] == ["system", "user"]
    user = messages[1]["content"]
    assert "integer division drills" in user
    for criterion in request["criteria"]:
        assert criterion["description"] in user
    assert "org/a" in user and "org/b" in user
    assert '"split": "train"' in user and '"split": "eval"' in user


def test_build_messages_truncates_long_fields() -> None:
    long_text = "x" * 5000
    row = _row("org/a", "s1")
    row["full_code"] = long_text
    messages = judge.build_messages(_request(), [{"split": "train", "row": row}])
    user = messages[1]["content"]
    assert long_text not in user
    assert "x" * judge.FIELD_LIMIT in user
    assert "x" * (judge.FIELD_LIMIT + 1) not in user


def test_build_messages_bounds_total_prompt() -> None:
    row = _row("org/a", "s1")
    row["full_code"] = "y" * judge.FIELD_LIMIT
    row["header"] = "y" * judge.FIELD_LIMIT
    chosen = [{"split": "train", "row": dict(row)} for _ in range(5)]
    messages = judge.build_messages(_request(), chosen)
    assert len(messages[1]["content"]) <= judge.PROMPT_LIMIT + len("...[truncated]")


# ------------------------------------- J6: review builder + J1 failure shape


def test_review_attempt_unconfigured_j1_caller_never_invoked(tmp_path: Path) -> None:
    caller, calls = _recording_caller(_VALID_PAYLOAD)
    review = judge.review_attempt(_request(), tmp_path, None, caller=caller)
    _assert_j1_shape(review, evidence_marker="not configured (D3)")
    assert review["aspects"][0]["evidence"] == (
        "judge not configured (D3): no endpoint called; nothing sent"
    )
    assert calls == []  # D3: no socket, no call


def test_review_attempt_configured_no_rows_j1_caller_never_invoked(tmp_path: Path) -> None:
    caller, calls = _recording_caller(_VALID_PAYLOAD)
    judge_cfg = {"model": "jm", "base_url": "http://judge:7/v1", "api_key": ""}
    review = judge.review_attempt(_request(), tmp_path, judge_cfg, caller=caller)
    _assert_j1_shape(review, evidence_marker="no sampleable rows")
    assert calls == []


def test_review_attempt_caller_raises_j1(tmp_path: Path) -> None:
    _write_splits(tmp_path, [_row("org/a", "s1")], [_row("org/b", "s2")])
    judge_cfg = {"model": "jm", "base_url": "http://judge:7/v1", "api_key": ""}
    review = judge.review_attempt(_request(), tmp_path, judge_cfg, caller=_exploding_caller())
    _assert_j1_shape(review, evidence_marker="judge failure")
    assert "RuntimeError" in review["aspects"][0]["evidence"]
    assert "exploded" in review["aspects"][0]["evidence"]


def test_review_attempt_corrupt_train_split_degrades_to_j1_caller_never_invoked(
    tmp_path: Path,
) -> None:
    # CA-V2-JUDGE iter2 (K1): a corrupt finalized split is a judge-side
    # fault, never an attempt abort — the read/sample step degrades to the
    # J1 shape BEFORE the caller is ever selected (no egress on bad data).
    category_dir = tmp_path / "python-exercises"
    category_dir.mkdir(parents=True)
    (category_dir / "train.jsonl").write_text(
        json.dumps(_row("org/a", "s1")) + "\nNOT JSON\n", encoding="utf-8"
    )
    (category_dir / "eval.jsonl").write_text(
        json.dumps(_row("org/b", "s2")) + "\n", encoding="utf-8"
    )
    judge_cfg = {"model": "jm", "base_url": "http://judge:7/v1", "api_key": ""}
    caller, calls = _recording_caller(_VALID_PAYLOAD)
    review = judge.review_attempt(_request(), tmp_path, judge_cfg, caller=caller)
    _assert_j1_shape(review, evidence_marker="judge failure")
    evidence = review["aspects"][0]["evidence"]
    assert "CorpusArchitectError" in evidence  # the exception type is named
    assert "train.jsonl" in evidence and "line 2" in evidence  # and its message
    assert calls == []  # the judge endpoint was never contacted


@pytest.mark.parametrize("payload", ["not json", "[]", '{"score": 5, "aspects": []}', '{"aspects": []}'])
def test_review_attempt_caller_bad_payload_j1(tmp_path: Path, payload: str) -> None:
    _write_splits(tmp_path, [_row("org/a", "s1")], [_row("org/b", "s2")])
    judge_cfg = {"model": "jm", "base_url": "http://judge:7/v1", "api_key": ""}
    review = judge.review_attempt(_request(), tmp_path, judge_cfg, caller=_recording_caller(payload)[0])
    _assert_j1_shape(review, evidence_marker="judge failure")


def test_review_attempt_success_shape(tmp_path: Path) -> None:
    train = [_row("org/b", "s1", 1), _row("org/b", "s2", 2), _row("org/a", "s3", 3)]
    eval_ = [_row("org/a", "s4", 4), _row("org/c", "s5", 5)]
    _write_splits(tmp_path, train, eval_)
    judge_cfg = {"model": "judge-model-1", "base_url": "http://judge:7/v1", "api_key": "jk"}
    caller, calls = _recording_caller(_VALID_PAYLOAD)
    review = judge.review_attempt(_request(), tmp_path, judge_cfg, caller=caller)
    assert review["assessed"] is True
    assert review["judge_model"] == "judge-model-1"  # J2: the model id ONLY
    assert "base_url" not in review["judge_model"] and "http" not in review["judge_model"]
    assert review["score"] == 0.75
    assert review["aspects"] == [
        {"name": "relevance", "assessment": "partially on-intent", "evidence": "2 of 5 rows match the intent"}
    ]
    assert review["sampled"] == sorted({"org/a", "org/b", "org/c"})  # J3 spelling
    assert review["reviewed_at"].endswith("Z")
    assert len(calls) == 1
    assert calls[0]["config"] == judge_cfg  # the caller saw the judge config
    assert [message["role"] for message in calls[0]["messages"]] == ["system", "user"]


def test_review_attempt_seed_threads_into_sampling(tmp_path: Path) -> None:
    train = [_row(f"org/t{i}", f"rev-{i}", i) for i in range(6)]
    eval_ = [_row(f"org/e{i}", f"rev-{i}", i) for i in range(4)]
    _write_splits(tmp_path, train, eval_)
    judge_cfg = {"model": "jm", "base_url": "http://judge:7/v1", "api_key": ""}

    prompts: list[str] = []

    def caller(cfg, messages):
        prompts.append(messages[1]["content"])
        return _VALID_PAYLOAD

    for seed in (0, 1):
        review = judge.review_attempt(_request(), tmp_path, judge_cfg, seed=seed, caller=caller)
        assert review["assessed"] is True
    assert prompts[0] != prompts[1]  # the sampled rows (hence the prompt) differ by seed


# ----------------------------------------------- J5: HTTP caller construction


def test_http_judge_caller_is_injectable_and_offline() -> None:
    # the caller factory exists and returns a callable; tests never invoke
    # it against a socket (the offline fence). The D3 no-socket invariant
    # is pinned by the unconfigured test above.
    caller = judge.http_judge_caller({"model": "m", "base_url": "http://judge:7/v1", "api_key": ""})
    assert callable(caller)
