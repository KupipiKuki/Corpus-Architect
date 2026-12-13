"""QAQC behavioural probe for CA-V2-CARRIES (C1, C2, C6, C7). Read-only."""
import inspect
import json
import sys

sys.path.insert(0, r"C:\Git\Corpus Architect")

from corpus_architect import evaluate, loop, runner

FAIL = []


def check(label, cond, detail=""):
    status = "PASS" if cond else "FAIL"
    if not cond:
        FAIL.append(label)
    print("[%s] %s %s" % (status, label, detail))


# ---------------------------------------------------------------- C1 providers
def manifest(category="python", datasets=None, duplicate_sources=None):
    return {
        "schema": 1,
        "categories": {
            category: {
                "train_rows": 100,
                "eval_rows": 12,
                "duplicates_skipped": 3,
                "duplicate_sources": duplicate_sources or {},
            }
        },
        "datasets": datasets or [],
    }


def ds(dataset_id, category="python"):
    return {"dataset_id": dataset_id, "category": category}


print("--- C1 ---")
m1 = manifest(datasets=[ds("kaggle:some-org/py-drills")],
              duplicate_sources={"huggingface": 0, "kaggle": 0})
p1 = evaluate.measure(m1, "python")["providers"]
check("C1 kaggle-with-zero-dups -> ['kaggle']", p1 == ["kaggle"], repr(p1))

m2 = manifest(datasets=[ds("nvidia/python-instruct"), ds("okopen/openorca")],
              duplicate_sources={"huggingface": 0, "kaggle": 0})
p2 = evaluate.measure(m2, "python")["providers"]
check("C1 all-HF -> ['huggingface']", p2 == ["huggingface"], repr(p2))

m3 = manifest(datasets=[ds("kaggle:org/x"), ds("nvidia/y"), ds("zzz/other", "other-cat")],
              duplicate_sources={"huggingface": 5, "kaggle": 0})
p3 = evaluate.measure(m3, "python")["providers"]
check("C1 category-scoped union -> ['huggingface','kaggle']", p3 == ["huggingface", "kaggle"], repr(p3))

res = evaluate.evaluate_criteria(
    {"shape": {"verifier": "python_ast_exec"},
     "criteria": [{"id": "C-03", "description": "d",
                   "check": {"type": "require_providers", "providers": ["kaggle"]}}]},
    evaluate.measure(m1, "python"), True, None,
)
check("C1 require_providers consumes widened set", res[0]["satisfied"] is True, repr(res[0]))

# providers are a list (sorted) -> schema/type sanity
check("C1 providers is a sorted list", isinstance(p3, list) and p3 == sorted(p3), repr(p3))

# ---------------------------------------------------------------- C2 view failures
print("--- C2 ---")
def report(total=None, lists=None, contributors=None):
    r = {"schema": 1, "mode": "export-check",
         "categories": {"python": {"view_failures": lists or [], "contributors": contributors or []}}}
    if total is not None:
        r["view_failures_total"] = total
    return r

ok, note = evaluate.mechanical_pass(report(total=1, lists=["a"]))
check("C2 composed 1-failure report reads 1", "1 view failure(s)" in note and "2 view failure(s)" not in note, note)
check("C2 boolean still False", ok is False, repr(ok))

ok2, note2 = evaluate.mechanical_pass(report(total=0, lists=[]))
check("C2 clean report -> True / 0", ok2 is True and "0 view failure(s)" in note2, note2)

ok3, note3 = evaluate.mechanical_pass(report(lists=["v1", "v2"]))
check("C2 absent total -> fallback to lists (2)", ok3 is False and "2 view failure(s)" in note3, note3)

ok4, note4 = evaluate.mechanical_pass(report(total=5, lists=["a"]))
check("C2 adjudicated total-wins on inconsistent reports", "5 view failure(s)" in note4, note4)

ok5, note5 = evaluate.mechanical_pass(report(total="1", lists=["a"]))
check("C2 non-int total falls back to lists", "1 view failure(s)" in note5, note5)

ok6, note6 = evaluate.mechanical_pass(report(total=True, lists=["a"]))
check("C2 bool total is not treated as an int", "1 view failure(s)" in note6, note6)

# ---------------------------------------------------------------- C6 dead param
print("--- C6 ---")
sig = inspect.signature(loop._harvest_failure_outcome)
check("C6 _harvest_failure_outcome has no params", len(sig.parameters) == 0, str(sig))
rsig = inspect.signature(loop.run_attempt)
check("C6 run_attempt exposes keyword-only max_attempts",
      "max_attempts" in rsig.parameters and
      rsig.parameters["max_attempts"].kind is inspect.Parameter.KEYWORD_ONLY,
      str(rsig))
src = inspect.getsource(loop)
check("C6 no HARVEST_MAX_ATTEMPTS literal in the exit-2 reason",
      "runner.HARVEST_MAX_ATTEMPTS" not in src.split("def run_attempt")[1].split("def ")[0].split("harvest refused")[1][:200],
      "")

# ---------------------------------------------------------------- C7 gate constant
print("--- C7 ---")
check("C7 evaluate.CONFIDENCE_GATE == 0.75", evaluate.CONFIDENCE_GATE == 0.75, repr(evaluate.CONFIDENCE_GATE))
import tomllib
with open(r"C:\Git\Corpus Architect\pyproject.toml", "rb") as fh:
    declared = tomllib.load(fh)["project"]["version"]
import corpus_architect
check("V1 pyproject version == __version__", declared == corpus_architect.__version__, "%s / %s" % (declared, corpus_architect.__version__))
check("V1 __version__ == 0.2.0", corpus_architect.__version__ == "0.2.0", corpus_architect.__version__)

print()
print("PROBE_FAILURES:", FAIL)
sys.exit(1 if FAIL else 0)
