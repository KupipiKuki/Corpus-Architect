"""corpus-architect CLI v1 (P1): run one deterministic attempt, or validate.

    corpus-architect run --request REQ.json --harvester PATH/to/gemma_dataset_harvester.py
                         [--llm-config llm.yaml] [--attempt N]
                         [--judge-config judge.yaml] [--judge-seed N]
                         [--actor ACTOR] [--authorize-attempt REASON]
    corpus-architect validate --request REQ.json
    corpus-architect inspect-skill --packet DIR
    corpus-architect lessons --request-dir DIR [--format md|json]
    corpus-architect status --request-dir DIR [--format md|json]
    corpus-architect abandon --request-dir DIR --actor ACTOR --reason REASON
    corpus-architect decide --request-dir DIR --attempt N --decision
                           submit|return-for-archival --actor ACTOR
                           [--reason TEXT] [--outbox DIR] [--format md|json]
    corpus-architect reconcile --request-dir DIR --harvester PATH
                               [--adopt-legacy]
                               [--close-local-markers --actor ACTOR --reason REASON]
    corpus-architect evidence --request-dir DIR [--attempt N] [--verify]
                              [--format md|json]
    corpus-architect backup --request-dir DIR --attempt N --out DIR
                            [--format md|json]
    corpus-architect restore --backup DIR --target DIR [--format md|json]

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

DBF-G3-DISPOSITION: `decide` persists the Project Architect's disposition on
a sealed pass-to-architect attempt as the immutable
<attempt_dir>/architect_decision.json sidecar, the byte-identical outbox
transport envelope and the acknowledgement receipt — handled BEFORE
load_request (no harvester, no LLM, no request validation). The sealed
attempt_record.json/attempt_seal.json are never written; replays are
idempotent and conflicting rulings are refused with nothing mutated.

DBF-G5-EVIDENCE: `evidence`/`backup`/`restore` are handled BEFORE
load_request too (no harvester, no LLM, no request validation). `evidence`
freezes/verifies the frozen evidence manifest of sealed attempts (freeze
under the G2 request lock; `--verify` read-only); `backup` copies the
attempt's Harvester state DB + output generation + frozen evidence into a
manifest-verified bundle (quiescent: the Harvester run lock must be
absent); `restore` verifies every bundle hash/pin before any write and
restores DB + output generation together. No SQLite access anywhere —
byte-copy only (docs/OPERATING_EVIDENCE_ROLLBACK.md).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Sequence

from . import __version__, disposition, evidence, feedback, judge, lifecycle
from .configgen import resolve_llm
from .errors import CorpusArchitectError
from .skill_packet import inspect_skill_packet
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
    run_parser.add_argument(
        "--actor",
        default=None,
        help="the caller authorizing this run (G2; required with --authorize-attempt "
        "for any attempt beyond the first and for any run on a closed request)",
    )
    run_parser.add_argument(
        "--authorize-attempt",
        dest="authorize_attempt",
        default=None,
        help="the authorization reason recorded in request_status.json (G2; required "
        "with --actor for another attempt or a closed request, which it reopens)",
    )

    validate_parser = subparsers.add_parser(
        "validate", help="validate + full-match-check a harvest request (no harvester invocation)"
    )
    validate_parser.add_argument("--request", required=True, help="path to the harvest_request JSON")

    skill_parser = subparsers.add_parser("inspect-skill", help="inspect staged skill evidence")
    skill_parser.add_argument("--packet", type=Path, required=True, help="staged skill packet directory")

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

    status_parser = subparsers.add_parser(
        "status",
        help="print the read-only request lifecycle status (G2: request_status.json, or a derived view)",
    )
    status_parser.add_argument("--request-dir", required=True, help="request directory")
    status_parser.add_argument(
        "--format", choices=("md", "json"), default="md", help="output format (default: md)"
    )

    abandon_parser = subparsers.add_parser(
        "abandon", help="close an existing OPEN request as abandoned (G2)"
    )
    abandon_parser.add_argument("--request-dir", required=True, help="request directory")
    abandon_parser.add_argument("--actor", required=True, help="who is abandoning the request")
    abandon_parser.add_argument("--reason", required=True, help="why the request is abandoned")

    decide_parser = subparsers.add_parser(
        "decide",
        help="record the Project Architect's disposition (submit | return-for-archival) on a "
        "sealed attempt as an immutable sidecar + outbox envelope + ack (G3)",
    )
    decide_parser.add_argument("--request-dir", required=True, help="request directory")
    decide_parser.add_argument(
        "--attempt", type=int, required=True, help="the sealed attempt number to rule on"
    )
    decide_parser.add_argument(
        "--decision",
        required=True,
        metavar="{submit,return-for-archival}",
        help="the disposition (validated against rule (f); a bad value is a bounded error)",
    )
    decide_parser.add_argument(
        "--actor", required=True, help="the Project Architect identity recording the ruling"
    )
    decide_parser.add_argument(
        "--reason", default=None, help="optional non-empty reason (bounded by 1000 chars)"
    )
    decide_parser.add_argument(
        "--outbox",
        default=None,
        help=f"transport outbox dir (default: <request-dir>/{disposition.OUTBOX_DIRNAME})",
    )
    decide_parser.add_argument(
        "--format", choices=("md", "json"), default="md", help="output format (default: md)"
    )

    reconcile_parser = subparsers.add_parser(
        "reconcile",
        help="reconcile the request lifecycle with the Harvester's attempt-local tombstones "
        "(G2; supported CLI paths only)",
    )
    reconcile_parser.add_argument("--request-dir", required=True, help="request directory")
    reconcile_parser.add_argument(
        "--harvester", required=True, help="path to gemma_dataset_harvester.py (subprocess only)"
    )
    reconcile_parser.add_argument(
        "--adopt-legacy",
        action="store_true",
        help="create request_status.json from the attempt records and seal every valid "
        "unsealed attempt via the finalization tail",
    )
    reconcile_parser.add_argument(
        "--close-local-markers",
        dest="close_local_markers",
        action="store_true",
        help="clear each open attempt-local tombstone via the supported --clear-request CLI "
        "(closed request only; requires --actor and --reason)",
    )
    reconcile_parser.add_argument("--actor", default=None, help="who is closing the local markers")
    reconcile_parser.add_argument("--reason", default=None, help="why the local markers are closed")

    evidence_parser = subparsers.add_parser(
        "evidence",
        help="freeze (or verify with --verify) the frozen evidence manifest of sealed attempts (G5)",
    )
    evidence_parser.add_argument("--request-dir", required=True, help="request directory")
    evidence_parser.add_argument(
        "--attempt",
        type=int,
        default=None,
        help="attempt number (default: every sealed attempt, sorted; error when there are none)",
    )
    evidence_parser.add_argument(
        "--verify",
        action="store_true",
        help="read-only verification of the existing manifest (recomputes every artifact "
        "hash; no lock, no writes)",
    )
    evidence_parser.add_argument(
        "--format", choices=("md", "json"), default="md", help="output format (default: md)"
    )

    backup_parser = subparsers.add_parser(
        "backup",
        help="quiescent byte-copy bundle of the state DB + output generation + frozen "
        "evidence (G5; requires a frozen evidence manifest)",
    )
    backup_parser.add_argument("--request-dir", required=True, help="request directory")
    backup_parser.add_argument("--attempt", type=int, required=True, help="the sealed attempt number")
    backup_parser.add_argument(
        "--out", required=True, help="bundle output dir (must not exist or be an empty directory)"
    )
    backup_parser.add_argument(
        "--format", choices=("md", "json"), default="md", help="output format (default: md)"
    )

    restore_parser = subparsers.add_parser(
        "restore",
        help="verify a backup bundle fully, then restore the DB + output generation "
        "together into the target (G5)",
    )
    restore_parser.add_argument("--backup", required=True, help="the backup bundle directory")
    restore_parser.add_argument(
        "--target", required=True, help="restore target dir (must not exist or be an empty directory)"
    )
    restore_parser.add_argument(
        "--format", choices=("md", "json"), default="md", help="output format (default: md)"
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "inspect-skill":
            print(json.dumps(inspect_skill_packet(args.packet), indent=2))
            return 0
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
        if args.command == "status":
            # DBF-G2-LIFECYCLE (L6): the read-only status view — handled
            # BEFORE load_request: no harvester, no request validation, no
            # writes.
            rendered = lifecycle.render_status(args.request_dir, fmt=args.format)
            print(rendered, end="")
            return 0
        if args.command == "abandon":
            print(lifecycle.abandon_request(args.request_dir, actor=args.actor, reason=args.reason), end="")
            return 0
        if args.command == "decide":
            # DBF-G3-DISPOSITION: the disposition surface — handled BEFORE
            # load_request: no harvester, no LLM, no request validation.
            result = disposition.decide(
                args.request_dir,
                args.attempt,
                args.decision,
                actor=args.actor,
                reason=args.reason,
                outbox_dir=args.outbox,
            )
            print(disposition.render(result, fmt=args.format), end="")
            return 0
        if args.command == "reconcile":
            receipt_path = lifecycle.reconcile(
                args.request_dir,
                harvester=args.harvester,
                adopt_legacy=args.adopt_legacy,
                close_local_markers=args.close_local_markers,
                actor=args.actor,
                reason=args.reason,
            )
            print(f"reconciliation receipt: {receipt_path}")
            return 0
        if args.command == "evidence":
            # DBF-G5-EVIDENCE (V3): the frozen-evidence surface — handled
            # BEFORE load_request: no harvester, no LLM, no request
            # validation. Freeze runs under the G2 request lock; --verify
            # is read-only (bounded errors + exit 1).
            print(
                evidence.evidence_command(
                    args.request_dir, args.attempt, verify=args.verify, fmt=args.format
                ),
                end="",
            )
            return 0
        if args.command == "backup":
            # DBF-G5-EVIDENCE (V4): the quiescent DB + output generation +
            # frozen evidence bundle — BEFORE load_request, under the G2
            # request lock, byte-copy only, source never modified.
            print(evidence.backup_command(args.request_dir, args.attempt, args.out, fmt=args.format), end="")
            return 0
        if args.command == "restore":
            # DBF-G5-EVIDENCE (V5): verify-then-restore — every bundle hash
            # and pin is verified BEFORE any write; a failure leaves the
            # target untouched.
            print(evidence.restore_command(args.backup, args.target, fmt=args.format), end="")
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
            actor=args.actor,
            authorize_attempt=args.authorize_attempt,
            lifecycle=True,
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
    if result.replayed:
        # DBF-G2-LIFECYCLE (L4): the sealed identical-payload replay — the
        # existing record returned unchanged, exit 0.
        print(
            f"replay: attempt {result.record['attempt']} is sealed for this exact "
            "payload; the existing record was returned unchanged"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
