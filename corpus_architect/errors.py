"""Typed, operator-bounded errors for the Corpus Architect CLI wrapper.

Every failure the wrapper surfaces to an operator is one of these; the CLI
turns them into a single bounded "error: ..." line and exit 1 — never a
traceback, never an unbounded repr (the harvester's bounded-error idiom).
"""

from __future__ import annotations


class CorpusArchitectError(Exception):
    """Base for operator-visible failures. The raiser bounds the message."""


class RequestError(CorpusArchitectError):
    """The harvest request file is missing, unreadable, or invalid (P2)."""


class LlmConfigError(CorpusArchitectError):
    """local_llm could not be resolved from --llm-config / env (design D3)."""


class WorkspaceError(CorpusArchitectError):
    """The attempt workspace could not be prepared."""


class RecordError(CorpusArchitectError):
    """The attempt record failed schema validation before persistence (P9)."""


class JudgeConfigError(CorpusArchitectError):
    """The advisory judge endpoint could not be resolved or is not distinct (D3, design §2)."""


class JudgeResponseError(CorpusArchitectError):
    """The advisory judge endpoint returned an unusable response (J4/J5)."""


class FeedbackError(CorpusArchitectError):
    """The read-only lessons summary could not be produced (CA-V2-FEEDBACK)."""


class LicensePolicyError(CorpusArchitectError):
    """The license-policy snapshot is invalid, or its application blocked
    finalization (G1, design DATABASE_FINALIZATION §3)."""


class LifecycleError(CorpusArchitectError):
    """The request lifecycle layer failed: invalid/unreadable request status,
    a conflicting payload or sealed-record integrity fault, a lock timeout,
    or a missing caller authorization (G2, design DATABASE_FINALIZATION §4)."""


class DispositionError(CorpusArchitectError):
    """The architect disposition layer failed: an unsealed/corrupt/tampered
    sealed attempt, a decision outside rule (f), a conflicting or corrupt
    existing disposition, or an untieable frozen package (G3,
    design DESIGN_G3_G5_FINALIZATION §1)."""


class EvidenceError(CorpusArchitectError):
    """The evidence/backup/restore layer failed: an unsealed or corrupt
    attempt, an unredactable generated config, a tampered/stale/missing
    frozen evidence manifest, a non-quiescent or incomplete backup source,
    or a bundle that failed strict verification before restore (G5,
    design DESIGN_G3_G5_FINALIZATION §3)."""
