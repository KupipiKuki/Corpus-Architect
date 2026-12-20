"""The harvester subprocess rail — four separate invocations (P4, P5, D5).

The wrapper invokes the harvester only via
subprocess.run([sys.executable, <harvester>, ...]) and never imports it.
The one-action guard (harvester _ACTION_LEVERS, reference :10275) forbids
combining action levers in one invocation, so the rail is FOUR separate
calls: open-request / harvest / export-check / clear-request. As defence
in depth this module refuses to even build an argv carrying two levers
(mirror of the harvester's lever set, pinned equal in tests).

Timing per invocation: argv, exit_code, started (ISO-8601 UTC, Z), and
elapsed seconds. Exit 2 on the harvest call is the held run lock: bounded
retry (D5, 3 attempts, exponential backoff), never a verdict.
"""

from __future__ import annotations

import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

from .errors import CorpusArchitectError

# D5: exit-2 (lock held) retry policy — 3 attempts with backoff, then blocked.
HARVEST_MAX_ATTEMPTS = 3
HARVEST_BACKOFF_BASE_S = 1.0

# Mirror of the harvester's _ACTION_LEVERS (read-only reference :10275).
ACTION_LEVERS = frozenset(
    {
        "--revise",
        "--recover",
        "--clear-schema-cache",
        "--list-deadletters",
        "--open-request",
        "--clear-request",
        "--list-requests",
        "--unlock",
        "--export-check",
        "--decide-license",
        "--decide-split-role",
        "--retire-source",
        "--defer-source",
        "--duplicate-report",
        "--release-build",
        "--release-gate",
    }
)


def utc_now() -> str:
    """ISO-8601 UTC second-precision stamp with the Z suffix (P8/P4)."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _num(value: float) -> str:
    """Render a numeric knob without a spurious .0 tail."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise CorpusArchitectError(f"knob value must be numeric, got {value!r}")
    return str(int(value)) if float(value).is_integer() else str(value)


def _assert_one_action(flags: Sequence[str]) -> None:
    """Refuse to build an argv carrying more than one action lever (P4)."""
    levers = [flag for flag in flags if flag in ACTION_LEVERS]
    if len(levers) > 1:
        raise CorpusArchitectError(
            f"one-action guard violated: {levers} cannot combine in one invocation"
        )


def invoke(harvester: Path | str, flags: Sequence[str], phase: str) -> dict[str, Any]:
    """Run one harvester invocation; return its rail record.

    No shell, argv list only; stdout/stderr are captured (text) and NOT
    replayed — the exit code and the return package are the interface.
    """
    _assert_one_action(flags)
    argv = [sys.executable, str(harvester), *flags]
    started = utc_now()
    t0 = time.monotonic()
    completed = subprocess.run(argv, capture_output=True, text=True, check=False)
    return {
        "phase": phase,
        "argv": argv,
        "exit_code": completed.returncode,
        "started": started,
        "elapsed_s": round(time.monotonic() - t0, 3),
    }


def open_request(harvester: Path | str, config_path: str, request_id: str) -> dict[str, Any]:
    """Invocation 1: open the request tombstone (TOMB-1, idempotent).

    --config rides because the tombstone lives in the state DB the
    GENERATED config selects — under the attempt dir, never a default.
    """
    return invoke(
        harvester, ["--config", str(config_path), "--open-request", request_id], "open-request"
    )


def harvest(
    harvester: Path | str,
    config_path: str,
    category: str,
    timeout_seconds: float,
    workers: int,
    kaggle_config: str | None = None,
    discovery_config: str | None = None,
) -> dict[str, Any]:
    """Invocation 2: harvest mode — knobs allowed, no action lever (P4)."""
    flags = [
        "--config",
        str(config_path),
        "--category",
        category,
        "--timeout",
        _num(timeout_seconds),
        "--workers",
        str(workers),
    ]
    if kaggle_config is not None:
        flags += ["--kaggle-config", str(kaggle_config)]
    if discovery_config is not None:
        flags += ["--discovery-config", str(discovery_config)]
    return invoke(harvester, flags, "harvest")


def export_check(harvester: Path | str, config_path: str) -> dict[str, Any]:
    """Invocation 3: the export gate check (exit 3 collected, not fatal, D6)."""
    return invoke(harvester, ["--config", str(config_path), "--export-check"], "export-check")


def clear_request(harvester: Path | str, config_path: str, request_id: str) -> dict[str, Any]:
    """Invocation 4: clear the tombstone on a TERMINAL outcome only (P10)."""
    return invoke(
        harvester, ["--config", str(config_path), "--clear-request", request_id], "clear-request"
    )


def decide_license(
    harvester: Path | str,
    config_path: str,
    category: str,
    dataset_id: str,
    decision: str,
    revision: str,
    reviewer: str,
    note: str,
) -> dict[str, Any]:
    """G1 (DBF-G1-POLICY): the supported one-action license decision lever
    (lock-guarded, idempotent in the Harvester). --decision-sha scopes the
    decision to the exact staging sha-key = the dataset revision."""
    return invoke(
        harvester,
        [
            "--config",
            str(config_path),
            "--category",
            category,
            "--decide-license",
            dataset_id,
            "--decision",
            decision,
            "--decision-sha",
            revision,
            "--decided-by",
            reviewer,
            "--decision-note",
            note,
        ],
        "decide-license",
    )


def harvest_with_retry(
    harvester: Path | str,
    config_path: str,
    category: str,
    timeout_seconds: float,
    workers: int,
    kaggle_config: str | None = None,
    discovery_config: str | None = None,
    *,
    max_attempts: int = HARVEST_MAX_ATTEMPTS,
    backoff_s: float = HARVEST_BACKOFF_BASE_S,
    sleep=time.sleep,
) -> list[dict[str, Any]]:
    """Harvest invocations for one attempt (D5).

    Returns the list of harvest rail records (1..max_attempts). Stops at
    the first exit != 2; exit 2 sleeps backoff * 2**i and retries, and the
    LAST attempt (still 2) is what the loop routes on as blocked — exit 2
    is never itself a verdict.
    """
    invocations: list[dict[str, Any]] = []
    for attempt_index in range(max_attempts):
        record = harvest(
            harvester,
            config_path,
            category,
            timeout_seconds,
            workers,
            kaggle_config=kaggle_config,
            discovery_config=discovery_config,
        )
        invocations.append(record)
        if record["exit_code"] != 2:
            break
        if attempt_index < max_attempts - 1:
            sleep(backoff_s * (2 ** attempt_index))
    return invocations
