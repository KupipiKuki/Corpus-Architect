"""QAQC independent probe (CA-V2-SCHEMA-HARDEN iter 1) - H1 MUTATION SENSITIVITY.

For each of the 30 new anchored negatives: COPY the repo to a scratch dir,
DROP (or loosen) the ONE schema constraint that the negative pins, run the
targeted pytest in the COPY, and record whether the suite REDS.

A mutation is KILLED when the targeted test fails (the negative stops
detecting the record).  The real repo is never touched.

Usage: python probe_mutations.py [--limit N]
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCHEMA_REL = Path("schemas") / "attempt_record.schema.json"

# (constraint label, schema pointer path, mutation kind, value, test id)
MUTATIONS = [
    ("type @ suitability_review", ["suitability_review"], "drop", "type", "suit_wrong_type"),
    ("type @ suitability_review.assessed", ["suitability_review", "assessed"], "drop", "type", "suit_assessed_wrong_type"),
    ("type @ suitability_review.judge_model", ["suitability_review", "judge_model"], "drop", "type", "suit_judge_model_wrong_type"),
    ("type @ suitability_review.aspects", ["suitability_review", "aspects"], "drop", "type", "suit_aspects_wrong_type"),
    ("type @ suitability_review.aspects.items", ["suitability_review", "aspects", "items"], "drop", "type", "suit_aspect_wrong_type"),
    ("type @ suitability_review.aspects.items.name", ["suitability_review", "aspects", "items", "name"], "drop", "type", "suit_aspect_name_wrong_type"),
    ("type @ suitability_review.aspects.items.assessment", ["suitability_review", "aspects", "items", "assessment"], "drop", "type", "suit_aspect_assessment_wrong_type"),
    ("type @ suitability_review.aspects.items.evidence", ["suitability_review", "aspects", "items", "evidence"], "drop", "type", "suit_aspect_evidence_wrong_type"),
    ("type @ suitability_review.sampled", ["suitability_review", "sampled"], "drop", "type", "suit_sampled_wrong_type"),
    ("type @ suitability_review.sampled.items", ["suitability_review", "sampled", "items"], "drop", "type", "suit_sampled_item_wrong_type"),
    ("type @ suitability_review.reviewed_at", ["suitability_review", "reviewed_at"], "drop", "type", "suit_reviewed_at_wrong_type"),
    ("type @ refine_proposal", ["refine_proposal"], "drop", "type", "refine_wrong_type"),
    ("type @ refine_proposal.rationale", ["refine_proposal", "rationale"], "drop", "type", "refine_rationale_wrong_type"),
    ("type @ refine_proposal.based_on_criteria", ["refine_proposal", "based_on_criteria"], "drop", "type", "refine_based_on_criteria_wrong_type"),
    ("type @ refine_proposal.based_on_criteria.items", ["refine_proposal", "based_on_criteria", "items"], "drop", "type", "refine_criteria_item_wrong_type"),
    ("type @ refine_proposal.proposed_search", ["refine_proposal", "proposed_search"], "drop", "type", "refine_search_wrong_type"),
    ("type @ refine_proposal.proposed_shape", ["refine_proposal", "proposed_shape"], "drop", "type", "refine_shape_wrong_type"),
    ("type @ refine_proposal.proposed_shape.modality", ["refine_proposal", "proposed_shape", "properties", "modality"], "drop", "type", "refine_modality_wrong_type"),
    ("type @ refine_proposal.proposed_shape.seq_len", ["refine_proposal", "proposed_shape", "properties", "seq_len"], "drop", "type", "refine_seq_len_wrong_type"),
    ("minLength @ suitability_review.judge_model", ["suitability_review", "properties", "judge_model"], "drop", "minLength", "suit_judge_model_empty"),
    ("minLength @ suitability_review.aspects.items.name", ["suitability_review", "properties", "aspects", "items", "properties", "name"], "drop", "minLength", "suit_aspect_name_empty"),
    ("minLength @ suitability_review.aspects.items.assessment", ["suitability_review", "properties", "aspects", "items", "properties", "assessment"], "drop", "minLength", "suit_aspect_assessment_empty"),
    ("minLength @ suitability_review.aspects.items.evidence", ["suitability_review", "properties", "aspects", "items", "properties", "evidence"], "drop", "minLength", "suit_aspect_evidence_empty"),
    ("minLength @ suitability_review.reviewed_at", ["suitability_review", "properties", "reviewed_at"], "drop", "minLength", "suit_reviewed_at_empty"),
    ("minLength @ refine_proposal.rationale", ["refine_proposal", "properties", "rationale"], "drop", "minLength", "refine_rationale_empty"),
    ("minLength @ refine_proposal.proposed_shape.modality", ["refine_proposal", "properties", "proposed_shape", "properties", "modality"], "drop", "minLength", "refine_modality_empty"),
    ("required(name) @ suitability_review.aspects.items", ["suitability_review", "properties", "aspects", "items"], "require_drop", "name", "suit_aspect_missing_name"),
    ("required(assessment) @ suitability_review.aspects.items", ["suitability_review", "properties", "aspects", "items"], "require_drop", "assessment", "suit_aspect_missing_assessment"),
    ("minProperties @ refine_proposal.proposed_shape", ["refine_proposal", "properties", "proposed_shape"], "drop", "minProperties", "refine_shape_empty_object"),
    ("minimum @ refine_proposal.proposed_shape.seq_len", ["refine_proposal", "properties", "proposed_shape", "properties", "seq_len"], "drop", "minimum", "refine_seq_len_zero"),
]


def node_at(schema, ptr):
    """Walk a schema pointer: property name / 'properties' container / 'items'."""
    node = schema
    for elem in ptr:
        if elem == "items":
            node = node["items"]
        elif elem == "properties":
            node = node["properties"]
        elif "properties" in node:
            node = node["properties"][elem]
        else:
            node = node[elem]
    return node


def apply_mutation(schema, ptr, kind, value):
    if kind == "drop":
        node = node_at(schema, ptr)
        if value not in node:
            raise KeyError("%s not in %r" % (value, node))
        del node[value]
    elif kind == "require_drop":
        node = node_at(schema, ptr)
        node["required"] = [r for r in node["required"] if r != value]
    else:
        raise ValueError(kind)


def main():
    limit = None
    if "--limit" in sys.argv:
        limit = int(sys.argv[sys.argv.index("--limit") + 1])

    scratch = Path(tempfile.gettempdir()) / "opencode" / "ca_v2_schema_harden_mut"
    if scratch.exists():
        shutil.rmtree(scratch)
    copy_root = scratch / "repo"
    shutil.copytree(
        REPO_ROOT,
        copy_root,
        ignore=shutil.ignore_patterns(".git", ".pytest_cache", "__pycache__", "attempts", "live", "qa_qc"),
    )
    pristine = (copy_root / SCHEMA_REL).read_text(encoding="utf-8")

    rows = []
    killed = 0
    for label, ptr, kind, value, test_name in MUTATIONS[:limit]:
        schema = json.loads(pristine)
        apply_mutation(schema, ptr, kind, value)
        (copy_root / SCHEMA_REL).write_text(
            json.dumps(schema, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
        )
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "tests/test_schemas.py", "-q", "--no-header",
             "-p", "no:cacheprovider", "-k", test_name],
            cwd=copy_root, capture_output=True, text=True,
        )
        red = proc.returncode != 0
        killed += 1 if red else 0
        tail = [ln for ln in proc.stdout.strip().splitlines() if ln.strip()][-1:]
        rows.append((label, test_name, "KILLED (suite RED)" if red else "SURVIVED", tail[0] if tail else ""))
        print("%-58s %-34s %-18s %s" % (label, test_name, rows[-1][2], rows[-1][3]))

    # control: unmutated copy must be green for the same targeted runs
    (copy_root / SCHEMA_REL).write_text(pristine, encoding="utf-8", newline="\n")
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/test_schemas.py", "-q", "--no-header",
         "-p", "no:cacheprovider"],
        cwd=copy_root, capture_output=True, text=True,
    )
    print()
    print("CONTROL (unmutated copy, full test_schemas.py): rc=%d %s"
          % (proc.returncode, proc.stdout.strip().splitlines()[-1]))
    print("MUTATIONS TESTED: %d   KILLED: %d   SURVIVED: %d"
          % (len(rows), killed, len(rows) - killed))
    shutil.rmtree(scratch, ignore_errors=True)
    print("scratch removed:", not scratch.exists())
    return 0 if killed == len(rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())