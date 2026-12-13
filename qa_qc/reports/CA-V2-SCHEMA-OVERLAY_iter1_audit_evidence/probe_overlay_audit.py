"""CA-V2-SCHEMA-OVERLAY iteration 1 - AUDITOR probe (independent of tests/ helpers).

Usage:  python probe_overlay_audit.py <repo_root>

Read-only. Loads schemas/attempt_record.schema.json from <repo_root>, the BASE
schema blob from git (ff8f9b1), the fixtures, the doc example (own extractor),
the persisted records under attempts/, and runs a base-vs-overlay DIFFERENTIAL
sweep over the suitability_review value space. Nothing is imported from tests/.
"""
from __future__ import annotations

import ast
import copy
import itertools
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

sys.dont_write_bytecode = True

import importlib.metadata
from jsonschema import Draft202012Validator

REPO = Path(sys.argv[1]).resolve()
BASE = "ff8f9b1"
SR = ("suitability_review",)
JM = ("suitability_review", "judge_model")
SC = ("suitability_review", "score")
fails = 0


def check(ok: bool, label: str, detail: object = "") -> None:
    global fails
    tag = "OK " if ok else "BAD"
    extra = f"  -- {detail}" if detail != "" else ""
    print(f"[{tag}] {label}{extra}")
    if not ok:
        fails += 1


def load(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


def blob(rev_path: str) -> bytes:
    out = subprocess.run(["git", "show", rev_path], capture_output=True, check=True, cwd=str(REPO))
    return out.stdout


schema = load(REPO / "schemas" / "attempt_record.schema.json")
base = json.loads(blob(f"{BASE}:schemas/attempt_record.schema.json").decode("utf-8"))
V = Draft202012Validator(schema)
VB = Draft202012Validator(base)


def errs(validator: Draft202012Validator, doc: object) -> list[tuple[str, tuple]]:
    return sorted((e.validator, tuple(e.absolute_path)) for e in validator.iter_errors(doc))


def review(assessed, judge, score, aspects=None, sampled=None) -> dict:
    return {
        "assessed": assessed,
        "judge_model": judge,
        "score": score,
        "aspects": [] if aspects is None else aspects,
        "sampled": [] if sampled is None else sampled,
        "reviewed_at": "2026-12-13T11:05:00Z",
    }


print(f"jsonschema {importlib.metadata.version('jsonschema')} | python {sys.version.split()[0]} | repo {REPO}")

# ---------------------------------------------------------------- P0 structure
print("\n=== P0: overlay structure (schema literals) ===")
allof = schema.get("allOf")
check(isinstance(allof, list) and len(allof) == 2, "top-level allOf is a list of exactly 2", type(allof).__name__ if allof is None else len(allof))
for i, (const, types) in enumerate(((True, {"judge_model": "string", "score": "number"}), (False, {"judge_model": "null", "score": "null"}))):
    e = allof[i]
    check(set(e) == {"description", "if", "then"}, f"allOf[{i}] keys == description/if/then (no else)", sorted(e))
    check(e["if"].get("required") == ["suitability_review"], f"allOf[{i}].if requires top-level suitability_review", e["if"].get("required"))
    inner = e["if"]["properties"]["suitability_review"]
    check(inner.get("required") == ["assessed"], f"allOf[{i}].if requires assessed inside", inner.get("required"))
    check(inner["properties"]["assessed"] == {"const": const}, f"allOf[{i}].if pins assessed const {const}", inner["properties"]["assessed"])
    then_props = e["then"]["properties"]["suitability_review"]["properties"]
    check(then_props == {k: {"type": t} for k, t in types.items()}, f"allOf[{i}].then types {types}", then_props)
    check(set(e["then"]) == {"properties"}, f"allOf[{i}].then has ONLY properties (no required/enum/bounds)", sorted(e["then"]))
    blob_text = json.dumps([e["if"], e["then"]])
    check("aspects" not in blob_text and "sampled" not in blob_text, f"allOf[{i}] if/then never mention aspects/sampled")
rest = copy.deepcopy(schema)
rest.pop("allOf")
rest["properties"]["suitability_review"]["description"] = base["properties"]["suitability_review"]["description"]
rest["properties"]["refine_proposal"]["description"] = base["properties"]["refine_proposal"]["description"]
check(rest == base, "schema minus allOf minus the two descriptions == BASE schema (diff is exactly +allOf, 2 description strings)")
check("not schema-expressible" not in schema["properties"]["suitability_review"]["description"], "coupling description no longer says 'not schema-expressible'")
check("not schema-expressible" not in schema["properties"]["refine_proposal"]["description"], "refine_proposal description no longer says 'not schema-expressible'")

# ------------------------------------------------------- P1 under-rejection
print("\n=== P1: incoherent shapes MUST be rejected at exact keyword+path ===")
suit = load(REPO / "tests" / "fixtures" / "valid_attempt_record_suitability.json")
v1 = load(REPO / "tests" / "fixtures" / "valid_attempt_record.json")


def with_review(review_dict: object) -> dict:
    rec = copy.deepcopy(v1)
    rec["suitability_review"] = review_dict
    return rec


for name, rv, expected in (
    ("true + (None, 0.62)", review(True, None, 0.62), {("type", JM)}),
    ("true + (str, None)", review(True, "google/gemini-3-flash", None), {("type", SC)}),
    ("true + (None, None)", review(True, None, None), {("type", JM), ("type", SC)}),
    ("true + ('', None)", review(True, "", None), {("minLength", JM), ("type", SC)}),
    ("false + (str, None)", review(False, "google/gemini-3-flash", None), {("type", JM)}),
    ("false + (None, 0.62)", review(False, None, 0.62), {("type", SC)}),
    ("false + (str, 0.62)", review(False, "google/gemini-3-flash", 0.62), {("type", JM), ("type", SC)}),
    ("false + ('', 0)", review(False, "", 0), {("type", JM), ("minLength", JM), ("type", SC)}),
    ("false + (None, int 1)", review(False, None, 1), {("type", SC)}),
    ("false + (None, NaN)", review(False, None, float("nan")), {("type", SC)}),
):
    got = set(errs(V, with_review(rv)))
    check(got == expected, f"assessed {name}: exact error set", f"extra={sorted(got - expected)} missing={sorted(expected - got)}" if got != expected else sorted(map(repr, got)))

# ---------------------------------------------- P2 inert / no spurious errors
print("\n=== P2: overlay must be INERT (no extra errors) when it must not fire ===")
for name, rec, expect in (
    ("no suitability_review (v1 fixture)", copy.deepcopy(v1), []),
    ("refine fixture (no review)", load(REPO / "tests" / "fixtures" / "valid_attempt_record_refine_proposal.json"), []),
    ("suitability_review removed from the suitability fixture", {k: v for k, v in copy.deepcopy(suit).items() if k != "suitability_review"}, []),
    ("suitability_review = null", with_review(None), [("type", SR)]),
    ("suitability_review = 'x'", with_review("x"), [("type", SR)]),
    ("suitability_review = []", with_review([]), [("type", SR)]),
    ("suitability_review = 1", with_review(1), [("type", SR)]),
    ("suitability_review = {}", with_review({}), [("required", SR)]),
    ("review without assessed", with_review({"judge_model": None, "score": None, "aspects": [], "sampled": [], "reviewed_at": "t"}), [("required", SR)]),
    ("review = {assessed: true} only", with_review({"assessed": True}), [("required", SR)]),
):
    eb, eo = errs(VB, rec), errs(V, rec)
    same, expect_ok = eb == eo, set(eo) == set(expect); check(same and expect_ok, f"{name}: error set == expected (as a set) and identical to base incl. multiplicity", f"base={eb} overlay={eo}" if not (same and expect_ok) else sorted(map(repr, set(eo))))

print("  (unlucky non-boolean `assessed` values - all already invalid at base; overlay must not crash and must not remove errors)")
for bad in (1, 0, "true", None, [], 1.0):
    rv = review(bad, None, None)
    eb, eo = errs(VB, with_review(rv)), errs(V, with_review(rv))
    check(len(eb) > 0 and set(eb) <= set(eo), f"assessed={bad!r}: invalid, overlay monotonic", f"base={eb} overlay={eo}")

# ------------------------------------------------- P3 coherent shapes VALID
print("\n=== P3: coherent shapes MUST stay VALID ===")
J1_ASPECT = {"name": "judge_error", "assessment": "The judge call failed; no suitability judgement was made.", "evidence": "configured judge model google/gemini-3-flash; no review produced"}
NORMAL_ASPECT = {"name": "freshness", "assessment": "Recent enough.", "evidence": "Sample shows 2025 records."}
for name, rv in (
    ("inconclusive (false, null pair, empty lists)", review(False, None, None)),
    ("J1 failed-judge (false, null pair, ONE judge_error aspect)", review(False, None, None, [J1_ASPECT])),
    ("J1 + sampled non-empty (sampled emptiness unconstrained)", review(False, None, None, [J1_ASPECT], ["org/name"])),
    ("inconclusive + TWO judge_error aspects (count uncapped)", review(False, None, None, [J1_ASPECT, dict(J1_ASPECT, evidence="second")])),
    ("inconclusive + a normal aspect + sampled (emptiness unconstrained)", review(False, None, None, [NORMAL_ASPECT], ["org/name"])),
    ("conclusive full review", copy.deepcopy(suit["suitability_review"])),
    ("conclusive, integer score 0 (inclusive bound)", review(True, "m", 0)),
    ("conclusive, integer score 1, empty aspects/sampled", review(True, "m", 1, [], [])),
    ("conclusive, NaN score (stays schema-legal; finite rule is reader-side)", review(True, "m", float("nan"))),
):
    check(errs(V, with_review(rv)) == [], f"{name}: VALID", errs(V, with_review(rv)))
check(errs(V, with_review(review(True, "m", float("inf")))) == [("maximum", SC)], "conclusive, +inf score still rejected at maximum (bound untouched)")

for name in ("valid_attempt_record.json", "valid_attempt_record_below_gate.json", "valid_attempt_record_mechanical_fail.json", "valid_attempt_record_suitability.json", "valid_attempt_record_refine_proposal.json"):
    doc = load(REPO / "tests" / "fixtures" / name)
    check(errs(V, doc) == [], f"fixture {name}: VALID", errs(V, doc))

ref = load(REPO / "tests" / "fixtures" / "valid_attempt_record_refine_proposal.json")
for dropped in ("proposed_search", "proposed_shape"):
    rec = copy.deepcopy(ref)
    del rec["refine_proposal"][dropped]
    check(errs(V, rec) == [], f"single-sided proposal (no {dropped}): VALID", errs(V, rec))


def strip_jsonc(block: str) -> str:
    out, i, n = [], 0, len(block)
    while i < n:
        c = block[i]
        if c == '"':
            j = i + 1
            while block[j] != '"':
                j += 2 if block[j] == "\\" else 1
            out.append(block[i : j + 1])
            i = j + 1
            continue
        if c == "/" and block[i + 1 : i + 2] == "/":
            i = block.index("\n", i)
            continue
        if c == "/" and block[i + 1 : i + 2] == "*":
            i = block.index("*/", i + 2) + 2
            continue
        out.append(c)
        i += 1
    return "".join(out)


text = (REPO / "docs" / "HARVEST_HANDOFF.md").read_text(encoding="utf-8")
doc_rec = None
for m in re.finditer(r"```jsonc?\n(.*?)```", text, flags=re.S):
    try:
        cand = json.loads(strip_jsonc(m.group(1)))
    except Exception:  # noqa: BLE001 - not every fenced block is a record
        continue
    if isinstance(cand, dict) and {"verdict", "measured", "outcome", "handoff"} <= set(cand):
        doc_rec = cand
        break
check(doc_rec is not None, "doc record example located in docs/HARVEST_HANDOFF.md (own extractor)")
if doc_rec is not None:
    check("suitability_review" not in doc_rec and errs(V, doc_rec) == [], "doc record example: no suitability_review, VALID", errs(V, doc_rec))

sys.path.insert(0, str(REPO))
import corpus_architect  # noqa: E402
from corpus_architect import request as ca_request  # noqa: E402

persisted = sorted(REPO.glob("attempts/*/attempt-*/attempt_record.json"))
print(f"  persisted wrapper records on disk: {len(persisted)}")
for p in persisted:
    doc = load(p)
    check("suitability_review" not in doc and errs(V, doc) == [] and errs(VB, doc) == [], f"persisted record {p.relative_to(REPO).as_posix()}: no review, VALID under base AND overlay", errs(V, doc))
    try:
        ca_request.validate_attempt_record(doc)
        check(True, "  ... and the PRODUCTION validator (request.validate_attempt_record) accepts it")
    except Exception as exc:  # noqa: BLE001
        check(False, "  ... production validator rejects it", repr(exc))

incoherent = with_review(review(True, None, None))
try:
    ca_request.validate_attempt_record(incoherent)
    check(False, "PRODUCTION validator accepts an incoherent record (assessed true, null pair)")
except Exception as exc:  # noqa: BLE001
    check(type(exc).__name__ == "RecordError" and "suitability_review/judge_model" in str(exc) and "suitability_review/score" in str(exc), "PRODUCTION validator raises RecordError on assessed-true + null pair, naming both property paths", f"{type(exc).__name__}: {exc}")

print("  (loop.py record builder - static AST read of the `record` dict keys)")
loop_path = REPO / "corpus_architect" / "loop.py"
builder_keys = None
for node in ast.walk(ast.parse(loop_path.read_text(encoding="utf-8"))):
    if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id == "record" and isinstance(node.value, ast.Dict):
        builder_keys = [k.value for k in node.value.keys]
check(builder_keys == ["request_id", "attempt", "handoff", "generated", "invocation", "package", "measured", "verdict", "outcome"], "loop.py `record` builder keys carry NO suitability_review / refine_proposal", builder_keys)

# ------------------------------------- P4 base-vs-overlay differential sweep
print("\n=== P4: differential sweep base -> overlay (monotonic; only incoherent shapes newly rejected) ===")
ASSESSSED = {"T": True, "F": False}
JUDGE = {"null": None, "empty": "", "str": "google/gemini-3-flash", "int": 7}
SCORE = {"null": None, "0": 0, "0.5": 0.5, "1": 1, "nan": float("nan"), "inf": float("inf"), "str": "0.5", "bool": True, "1.5": 1.5, "neg": -0.1}
ASPECTS = {"empty": [], "j1": [J1_ASPECT], "two": [J1_ASPECT, dict(J1_ASPECT, evidence="second")], "normal": [NORMAL_ASPECT]}
SAMPLED = {"empty": [], "one": ["org/name"]}
total = base_valid = overlay_valid = newly = 0
bad_monotonic = bad_over = bad_under = 0
examples: dict[str, list[str]] = {}
for (ak, av), (jk, jv), (sk, sv), (pk, pv), (mk, mv) in itertools.product(ASSESSSED.items(), JUDGE.items(), SCORE.items(), ASPECTS.items(), SAMPLED.items()):
    rec = with_review(review(av, jv, sv, pv, mv))
    eb, eo = errs(VB, rec), errs(V, rec)
    total += 1
    if not set(eb) <= set(eo):
        bad_monotonic += 1
    if eb:
        continue
    base_valid += 1
    coherent = (av is True and jv is not None and sv is not None) or (av is False and jv is None and sv is None)
    expect = set()
    if av is True:
        if jv is None:
            expect.add(("type", JM))
        if sv is None:
            expect.add(("type", SC))
    else:
        if jv is not None:
            expect.add(("type", JM))
        if sv is not None:
            expect.add(("type", SC))
    key = f"assessed={ak} judge={jk} score={sk} aspects={pk} sampled={mk}"
    if coherent:
        if eo != []:
            bad_over += 1
            examples.setdefault("OVER-REJECTED", []).append(key)
    else:
        newly += 1
        if set(eo) != expect:
            bad_under += 1
            examples.setdefault("WRONG-REJECTION-SET", []).append(f"{key} -> {eo}")
    if eo == []:
        overlay_valid += 1
print(f"  shapes={total} base-valid={base_valid} overlay-valid={overlay_valid} newly-rejected(incoherent)={newly}")
check(bad_monotonic == 0, "monotonic: the overlay never REMOVES a base error", bad_monotonic)
check(bad_over == 0, "no over-rejection: every base-valid COHERENT shape is still valid", examples.get("OVER-REJECTED", [])[:3])
check(bad_under == 0, "no under-rejection: every base-valid INCOHERENT shape is rejected at exactly the violated `type` paths", examples.get("WRONG-REJECTION-SET", [])[:3])
check(overlay_valid == base_valid - newly, "overlay-valid == base-valid - incoherent", f"{overlay_valid} vs {base_valid}-{newly}")
check(newly > 0 and overlay_valid > 0, "sweep is non-degenerate (both classes exercised)", f"newly={newly} still-valid={overlay_valid}")

# --------------------------------------------- P5 test-module + version reads
print("\n=== P5: test module AST diff (base ff8f9b1 vs worktree), NaN test bytes, version literals ===")
cur_src = (REPO / "tests" / "test_schemas.py").read_text(encoding="utf-8")
base_src = blob(f"{BASE}:tests/test_schemas.py").decode("utf-8")


def functions(src: str) -> dict[str, str]:
    out = {}
    for node in ast.parse(src).body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            node = copy.deepcopy(node)
            if node.body and isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant) and isinstance(node.body[0].value.value, str):
                node.body = node.body[1:]
            out[node.name] = ast.dump(node, include_attributes=False)
    return out


fb, fc = functions(base_src), functions(cur_src)
added = sorted(set(fc) - set(fb))
removed = sorted(set(fb) - set(fc))
changed = sorted(n for n in set(fc) & set(fb) if fc[n] != fb[n])
print(f"  ADDED={added}\n  REMOVED={removed}\n  CHANGED={changed}\n  UNCHANGED={sum(1 for n in set(fc) & set(fb) if fc[n] == fb[n])}")
check(added == ["_assert_exact_rejections", "test_j1_failed_judge_shape_validates", "test_single_sided_proposals_validate"], "ADDED == helper + 2 positives")
check(removed == [], "REMOVED == none")
check(changed == ["test_assessed_true_iff_judge_model_and_score_present", "test_score_is_none_iff_judge_model_is_none"], "CHANGED (docstrings stripped) == exactly the 2 rewritten tests")


def segment(src: str, name: str) -> str:
    for node in ast.parse(src).body:
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return "\n".join(src.splitlines()[node.lineno - 1 : node.end_lineno])
    raise KeyError(name)


NAN_TEST = "test_nan_score_is_schema_legal_but_rejected_by_the_finite_predicate"
check(segment(base_src, NAN_TEST) == segment(cur_src, NAN_TEST), "NaN test source segment BYTE-identical to base")
check(segment(base_src, "test_inconclusive_review_validates") == segment(cur_src, "test_inconclusive_review_validates"), "inconclusive positive BYTE-identical to base")
for pname in ("_assessed_review_is_conclusive", "_score_nullity_matches_judge"):
    check(segment(base_src, pname) != segment(cur_src, pname) and functions(base_src)[pname] == functions(cur_src)[pname], f"predicate {pname}: only the docstring changed (body AST-identical to base)")


def module_nonfunction(src: str) -> list[str]:
    out = []
    for node in ast.parse(src).body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.ImportFrom, ast.Import)):
            continue
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            continue  # module docstring
        out.append(ast.dump(node, include_attributes=False))
    return out


check(module_nonfunction(base_src) == module_nonfunction(cur_src), "every module-level non-function, non-docstring statement AST-identical (no table/constant touched)")

pyproject = tomllib.load((REPO / "pyproject.toml").open("rb"))["project"]["version"]
cli = subprocess.run([sys.executable, "-m", "corpus_architect", "--version"], cwd=str(REPO), capture_output=True, text=True)
check(pyproject == "0.4.0" and corpus_architect.__version__ == "0.4.0" and cli.stdout.strip() == "corpus-architect 0.4.0" and cli.returncode == 0, "version 0.4.0 in pyproject + __version__ + live --version", f"{pyproject} / {corpus_architect.__version__} / {cli.stdout.strip()!r}")
wsrc = (REPO / "tests" / "test_cli_wrapper.py").read_text(encoding="utf-8")
check("def test_version_drift_pin" in wsrc and "pyproject.toml" in wsrc and "__version__" in wsrc and "--version" in wsrc, "drift pin reads pyproject + __version__ + live --version")

print(f"\nPROBE RESULT: {'ALL OK' if fails == 0 else f'{fails} BAD'}")
sys.exit(1 if fails else 0)
