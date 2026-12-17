"""corpus-architect CLI v1 (P1): run one deterministic attempt, or validate.

    corpus-architect run --request REQ.json --harvester PATH/to/gemma_dataset_harvester.py
                         [--llm-config llm.yaml] [--attempt N]
                         [--judge-config judge.yaml] [--judge-seed N]
    corpus-architect validate --request REQ.json
    corpus-architect lessons --request-dir DIR [--format md|json]

Exit codes: 0 success; 1 a bounded operator error (invalid request,
unresolved llm/judge config, non-distinct judge endpoint, missing
harvester script, record fault). The run command exits 0 whenever an
attempt completes and its record persists — including the blocked
outcome: the routing is data in the record, not the process status
(design §1: v1 records; the owner judges). The harvester is never
imported; `validate` never invokes it (P1). The judge (CA-V2-JUDGE) is
ADVISORY and optional: without --judge-config / CA_JUDGE_* the run skips
it with no egress (D3) and records the J1 suitability shape.

CA-V2-FEEDBACK: `lessons` is the read-only, reference-first digest of a
request's lessons_learned.jsonl — handled BEFORE load_request (no
harvester, no LLM, no request validation), printed to stdout, writing
nothing. Reference only: it never changes category selection.
"""

from __future__ import annotations

import argparse
import sys
from typing import Sequence

from . import __version__, feedback, judge
from .configgen import resolve_llm
from .errors import CorpusArchitectError
from .license_policy import load_policy_snapshot
from .loop import run_attempt
from .request import load_request


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="corpus-architect",
        description="Corpus Architect CLI-wrapper v1: the deterministic harvest loop.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="execute one harvest attempt")
    run_parser.add_argument("--request", required=True, help="path to the harvest_request JSON")
    run_parser.add_argument(
        "--harvester", required=True, help="path to gemma_dataset_harvester.py (subprocess only)"
    )
    run_parser.add_argument(
        "--llm-config",
        default=None,
        help="YAML {model, base_url, api_key}; env fallback CA_LLM_MODEL/CA_LLM_BASE_URL/CA_LLM_API_KEY",
    )
    run_parser.add_argument(
        "--judge-config",
        default=None,
        help="YAML {model, base_url, api_key} for the ADVISORY judge; env fallback "
        "CA_JUDGE_MODEL/CA_JUDGE_BASE_URL/CA_JUDGE_API_KEY; unset skips the judge (D3)",
    )
    run_parser.add_argument(
        "--judge-seed",
        type=int,
        default=judge.DEFAULT_JUDGE_SEED,
        help="sampling seed for the judge's deterministic 3-train/2-eval sample (D1; default 0)",
    )
    run_parser.add_argument("--attempt", type=int, default=None, help="attempt number (default: from the request workspace dir)")
    run_parser.add_argument(
        "--license-policy",
        default=None,
        help="path to the owner-approved license-policy snapshot (YAML/JSON); validated "
        "before any harvester invocation (G1; no default, no env fallback)",
    )

    validate_parser = subparsers.add_parser(
        "validate", help="validate + full-match-check a harvest request (no harvester invocation)"
    )
    validate_parser.add_argument("--request", required=True, help="path to the harvest_request JSON")

    lessons_parser = subparsers.add_parser(
        "lessons",
        help="print a read-only reference summary of a request's lessons_learned.jsonl (CA-V2-FEEDBACK)",
    )
    lessons_parser.add_argument(
        "--request-dir", required=True, help="request directory holding lessons_learned.jsonl"
    )
    lessons_parser.add_argument(
        "--format",
        choices=("md", "json"),
        default="md",
        help="output format (default: md)",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "lessons":
            # CA-V2-FEEDBACK: the read-only reference digest — handled BEFORE
            # load_request: no harvester, no LLM, no request validation, no
            # writes. Reference only; it never changes category selection.
            entries, malformed = feedback.load_lessons(args.request_dir)
            summary = feedback.summarize_lessons(entries, malformed)
            rendered = (
                feedback.render_json(summary)
                if args.format == "json"
                else feedback.render_markdown(summary)
            )
            print(rendered, end="")
            return 0
        request = load_request(args.request)
        if args.command == "validate":
            print(f"request OK: {request['request_id']}")
            return 0
        llm = resolve_llm(args.llm_config)
        judge_config = judge.resolve_judge(args.judge_config)
        judge.assert_distinct_endpoint(judge_config, llm)  # asymmetric verification (J2)
        # DBF-G1-POLICY: the snapshot is validated BEFORE run_attempt — an
        # invalid/missing snapshot is a bounded error with no workspace and
        # no harvester invocation (P2/P6).
        policy = (
            load_policy_snapshot(args.license_policy)
            if args.license_policy is not None
            else None
        )
        result = run_attempt(
            request,
            args.harvester,
            llm,
            attempt=args.attempt,
            judge=judge_config,
            judge_seed=args.judge_seed,
            license_policy=policy,
        )
    except CorpusArchitectError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    verdict = result.record["verdict"]
    print(f"attempt_record: {result.attempt_dir / 'attempt_record.json'}")
    print(
        f"outcome: {result.record['outcome']} "
        f"confidence: {round(verdict['confidence'], 4)} "
        f"accepted: {verdict['accepted']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
