"""Corpus Architect — the harvest intelligence layer (CLI-wrapper v1).

v1 is the deterministic loop: translate a harvest_request into harvester
CLI invocations, collect the return package, measure, evaluate the
declared criteria, route, persist the attempt record, and manage the
request tombstone (docs/DESIGN_CLI_WRAPPER_V1.md). The wrapper never
imports the harvester — subprocess only (CONTRACT.md §7, design §8).
"""

from __future__ import annotations

__all__ = ["__version__"]

__version__ = "0.12.0"
