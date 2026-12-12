"""corpus-architect CLI v1 (P1): run one deterministic attempt, or validate.

    corpus-architect run --request REQ.json --harvester PATH/to/gemma_dataset_harvester.py
                         [--llm-config llm.yaml] [--attempt N]
    corpus-architect validate --request REQ.json

Exit codes: 0 success; 1 a bounded operator error (invalid request,
unresolved llm config, missing harvester script, record fault). The run
command exits 0 whenever an attempt completes and its record persists —
including the blocked outcome: the routing is data in the record, not the
process status (design §1: v1 records; the owner judges). The harvester is
never imported; `validate` never invokes it (P1).
"""

from __future__ import annotations

import argparse
import sys
from typing import Sequence

from . import __version__
from .configgen import resolve_llm
from .errors import CorpusArchitectError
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
    run_parser.add_argument("--attempt", type=int, default=None, help="attempt number (default: from the request workspace dir)")

    validate_parser = subparsers.add_parser(
        "validate", help="validate + full-match-check a harvest request (no harvester invocation)"
    )
    validate_parser.add_argument("--request", required=True, help="path to the harvest_request JSON")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        request = load_request(args.request)
        if args.command == "validate":
            print(f"request OK: {request['request_id']}")
            return 0
        llm = resolve_llm(args.llm_config)
        result = run_attempt(request, args.harvester, llm, attempt=args.attempt)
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
