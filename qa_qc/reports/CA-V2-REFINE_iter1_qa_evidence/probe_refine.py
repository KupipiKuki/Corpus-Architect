#!/usr/bin/env python
"""Independent QAQC probe for CA-V2-REFINE (iteration 1).

Run from the repo root:
    python qa_qc/reports/CA-V2-REFINE_iter1_qa_evidence/probe_refine.py

Re-derives the rule table independently, checks the routing tests, the fences and
EOL, validates each proposal against the real attempt schema, and re-runs the three
R4 mutants on COPIES (plus a pristine control). Prints PASS/FAIL per check and
exits 0 only if everything passes.
"""

from __future__ import annotations

import ast
import copy
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
BASE = "86e00d2"
CHANGED = [
    "corpus_architect/__init__.py",
    "corpus_architect/loop.py",
    "corpus_architect/refine.py",
    "pyproject.toml",
    "tests/test_refine.py",
    "tests/test_cli_wrapper.py",
]
FENCED = [
    "schemas",
    "docs",
    "tests/fixtures",
    "README.md",
    "LICENSE",
    ".gitattributes",
    ".gitignore",
    ".github",
    "qa_qc/cycle_log.md",
    "corpus_architect/evaluate.py",
    "corpus_architect/runner.py",
    "corpus_architect/configgen.py",
    "corpus_architect/request.py",
    "corpus_architect/judge.py",
]
MUTANTS = [
    ("(a) always propose", "corpus_architect/refine.py",
     "    # Rule 3: no expressible tightening (min_new_rows, require_providers,\n"
     "    # a dup failure at seq_len == 1, a non-swappable verifier).\n"
     "    return None\n",
     "    return {\"rationale\": \"mutant\", \"based_on_criteria\": [\"C-01\"], "
     "\"proposed_shape\": {\"seq_len\": 1}}\n",
     "test_dup_failure_at_seq_len_one_returns_none"),
    ("(b) no cap", "corpus_architect/loop.py",
     "        elif dirs.attempt > refine.REFINE_MAX_ATTEMPTS:", "        elif False:",
     "test_attempt_four_below_gate_routes_terminal_exhausted_at_the_cap"),
    ("(c) proposal on request-more", "corpus_architect/loop.py",
     '    if outcome == "refine":', '    if outcome in {"refine", "request-more"}:',
     "test_below_gate_too_few_rows_routes_request_more_no_proposal"),
]
ROUTING_TESTS = [
    "test_below_gate_dup_failure_routes_refine_with_persisted_proposal",
    "test_below_gate_too_few_rows_routes_request_more_no_proposal",
    "test_attempt_four_below_gate_routes_terminal_exhausted_at_the_cap",
    "test_judge_scores_never_change_the_refine_request_more_or_cap_decisions",
    "test_protocol_names_deterministic_tightening_only_refine",
]
RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> bool:
    RESULTS.append((name, bool(ok), detail))
    print(("PASS  " if ok else "FAIL  ") + name + (("  -- " + detail) if detail else ""))
    return bool(ok)


def run(argv: list[str], cwd: Path = REPO) -> subprocess.CompletedProcess[str]:
    return subprocess.run(argv, cwd=str(cwd), capture_output=True, text=True)


def git(*args: str) -> subprocess.CompletedProcess[str]:
    return run(["git", *args])


def strip_docstrings(tree: ast.AST) -> ast.AST:
    tree = copy.deepcopy(tree)

    class _Strip(ast.NodeTransformer):
        def _strip(self, node):
            body = getattr(node, "body", None)
            if (isinstance(body, list) and body and isinstance(body[0], ast.Expr)
                    and isinstance(body[0].value, ast.Constant)
                    and isinstance(body[0].value.value, str)):
                node.body = body[1:] or [ast.Pass()]
            return node

        def visit_FunctionDef(self, node):
            self.generic_visit(node); return self._strip(node)

        def visit_AsyncFunctionDef(self, node):
            self.generic_visit(node); return self._strip(node)

        def visit_ClassDef(self, node):
            self.generic_visit(node); return self._strip(node)

        def visit_Module(self, node):
            self.generic_visit(node); return self._strip(node)

    return _Strip().visit(tree)


def functions(src: str) -> dict[str, str]:
    tree = strip_docstrings(ast.parse(src))
    out: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out[node.name] = ast.dump(node, include_attributes=False)
    return out


CHECK = {
    "min_new_rows": {"type": "min_new_rows", "value": 10},
    "max_dup_ratio": {"type": "max_dup_ratio", "value": 0.1},
    "require_providers": {"type": "require_providers", "providers": ["kaggle"]},
    "min_test_pass_rate": {"type": "min_test_pass_rate", "value": 0.5},
}


def request(check_types, seq_len=8, verifier="python_io_exec"):
    return {
        "criteria": [
            {"id": f"C-0{i+1}", "description": "c", "check": dict(CHECK[ct])}
            for i, ct in enumerate(check_types)
        ],
        "shape": {"modality": "code", "seq_len": seq_len, "verifier": verifier},
    }


def results(*ids, satisfied=False):
    return [{"criterion_id": i, "satisfied": satisfied, "evidence": f"{i} evidence"} for i in ids]


def shape_of(proposal):
    return (proposal or {}).get("proposed_shape", {})


def main() -> int:
    sys.path.insert(0, str(REPO))
    from corpus_architect import refine as R  # noqa: E402
    import jsonschema  # noqa: E402

    # 1 battery
    p = run([sys.executable, "-m", "pytest", "tests", "-q"])
    tail = (p.stdout.strip().splitlines() or [""])[-1]
    check("pytest suite", p.returncode == 0 and "302 passed" in tail, tail)

    p = run([sys.executable, "-m", "pyflakes", "corpus_architect", "tests"])
    check("pyflakes", p.returncode == 0 and not p.stdout.strip(), f"exit={p.returncode}")

    p = run([sys.executable, "-m", "corpus_architect", "--version"])
    check("version 0.6.0", p.returncode == 0 and p.stdout.strip().endswith("0.6.0"), p.stdout.strip())

    p = run([sys.executable, "-c",
             "import json,jsonschema;"
             "[jsonschema.Draft202012Validator.check_schema(json.load(open(f,encoding='utf-8')))"
             " for f in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']];"
             "print('ok')"])
    check("schemas compile", p.returncode == 0 and p.stdout.strip() == "ok")

    # 2 EOL + fences
    bad = {rel: (REPO / rel).read_bytes().count(b"\r") for rel in CHANGED if (REPO / rel).exists()}
    check("EOL CR=0", all(v == 0 for v in bad.values()), str({k: v for k, v in bad.items() if v}))
    p = git("diff", BASE, "--", *FENCED)
    check("fenced files byte-identical", p.returncode == 0 and not p.stdout.strip(), p.stdout.strip()[:200])

    # 3 test integrity
    base_src = git("show", f"{BASE}:tests/test_cli_wrapper.py").stdout
    cur_src = (REPO / "tests/test_cli_wrapper.py").read_text(encoding="utf-8")
    bf, cf = functions(base_src), functions(cur_src)
    removed = sorted(set(bf) - set(cf))
    changed = sorted(n for n in set(bf) & set(cf) if bf[n] != cf[n])
    # The refine route legitimately changes below-gate routing, so two pins must
    # adapt. Both were architect-inspected: `test_below_gate_routes_request_more`
    # keeps its assertions on a no-tightening criterion, and the judge-invariance
    # test switches the expected outcome to refine and ADDS a proposal-equality
    # assertion. Any OTHER changed/removed function is a finding.
    expected_changed = {
        "test_below_gate_routes_request_more",
        "test_advisory_invariance_judge_score_one_keeps_below_gate_routing",
    }
    unexpected = [n for n in changed if n not in expected_changed]
    check("no unexpected prior-test change", not removed and not unexpected,
          f"removed={removed} changed={changed} unexpected={unexpected}")
    check("test_refine.py is new", git("cat-file", "-e", f"{BASE}:tests/test_refine.py").returncode != 0)

    # 4 rule table, independently derived
    check("REFINE_MAX_ATTEMPTS == 3", R.REFINE_MAX_ATTEMPTS == 3)
    p1 = R.propose_refinement(request(["max_dup_ratio"], seq_len=8), results("C-01"))
    check("dup -> seq_len halved", shape_of(p1) == {"seq_len": 4} and p1["based_on_criteria"] == ["C-01"]
          and bool(p1["rationale"]), str(shape_of(p1)))
    p2 = R.propose_refinement(request(["max_dup_ratio"], seq_len=5), results("C-01"))
    check("dup -> floor halving (5->2)", shape_of(p2) == {"seq_len": 2}, str(shape_of(p2)))
    p3 = R.propose_refinement(request(["max_dup_ratio"], seq_len=1), results("C-01"))
    check("dup at seq_len 1 -> None", p3 is None)
    p4 = R.propose_refinement(request(["min_test_pass_rate"], verifier="python_io_exec"), results("C-01"))
    check("io_exec -> ast_exec", shape_of(p4) == {"verifier": "python_ast_exec"}, str(shape_of(p4)))
    p5 = R.propose_refinement(request(["min_test_pass_rate"], verifier="python_ast_exec"), results("C-01"))
    check("ast_exec -> io_exec", shape_of(p5) == {"verifier": "python_io_exec"}, str(shape_of(p5)))
    p6 = R.propose_refinement(request(["min_test_pass_rate"], verifier="java_static"), results("C-01"))
    check("non-swappable verifier -> None", p6 is None)
    p7 = R.propose_refinement(request(["min_new_rows"]), results("C-01"))
    check("min_new_rows -> None", p7 is None)
    p8 = R.propose_refinement(request(["require_providers"]), results("C-01"))
    check("require_providers -> None", p8 is None)
    p9 = R.propose_refinement(request(["max_dup_ratio"]), results("C-01", satisfied=True))
    check("all satisfied -> None", p9 is None)
    p10 = R.propose_refinement(request(["max_dup_ratio", "min_test_pass_rate"], seq_len=8),
                               results("C-01", "C-02"))
    check("multi-failure priority: dup wins", shape_of(p10) == {"seq_len": 4}
          and p10["based_on_criteria"] == ["C-01"], str(p10))
    p11 = R.propose_refinement(request(["min_new_rows", "max_dup_ratio"], seq_len=8),
                               results("C-01", "C-02"))
    check("dup wins over an earlier non-tightening failure", shape_of(p11) == {"seq_len": 4}
          and p11["based_on_criteria"] == ["C-02"], str(p11))

    # 5 every proposal is schema-legal inside the real refine fixture
    fixture = json.loads((REPO / "tests/fixtures/valid_attempt_record_refine_proposal.json").read_text(encoding="utf-8"))
    schema = json.loads((REPO / "schemas/attempt_record.schema.json").read_text(encoding="utf-8"))
    validator = jsonschema.Draft202012Validator(schema)
    ok = True
    for proposal in (p1, p2, p4, p5, p10, p11):
        rec = copy.deepcopy(fixture)
        rec["refine_proposal"] = proposal
        rec["outcome"] = "refine"
        ok = ok and not list(validator.iter_errors(rec))
    check("every proposal is schema-valid", ok)

    # 6 routing tests (already in the suite; run them explicitly)
    rc, out = (lambda r: (r.returncode, r.stdout + r.stderr))(
        run([sys.executable, "-m", "pytest", "tests", "-q", "-k",
             " or ".join(ROUTING_TESTS)], cwd=REPO))
    check("five routing/protocol tests pass", rc == 0 and "5 passed" in out,
          (out.strip().splitlines() or [""])[-1])

    # 7 mutants on copies + pristine control
    def copy_repo(dest: Path) -> None:
        for name in ("corpus_architect", "tests", "schemas", "docs"):
            shutil.copytree(REPO / name, dest / name)
        shutil.copy2(REPO / "pyproject.toml", dest / "pyproject.toml")

    def run_target(cwd: Path, selector: str) -> tuple[int, str]:
        p = run([sys.executable, "-m", "pytest", "tests", "-q", "-k", selector], cwd=cwd)
        return p.returncode, p.stdout + p.stderr

    def compiles(path: Path) -> bool:
        return run([sys.executable, "-m", "py_compile", str(path)], cwd=path.parent).returncode == 0

    with tempfile.TemporaryDirectory() as td:
        control = Path(td) / "control"
        copy_repo(control)
        control_codes = [run_target(control, sel)[0] for *_, sel in MUTANTS]
        check("pristine control passes all three kill tests", all(rc == 0 for rc in control_codes),
              f"exit codes={control_codes}")
        for label, rel, old, new, selector in MUTANTS:
            dest = Path(td) / label.split()[0].strip("()")
            copy_repo(dest)
            target = dest / rel
            src = target.read_text(encoding="utf-8")
            if old not in src:
                check(f"mutant {label} killed", False, "anchor not found")
                continue
            target.write_text(src.replace(old, new, 1), encoding="utf-8")
            if not compiles(target):
                check(f"mutant {label} killed", False, "mutation produced a SyntaxError (probe defect)")
                continue
            rc, out = run_target(dest, selector)
            summary = next((ln.strip() for ln in out.splitlines() if "failed" in ln.lower()), "")
            check(f"mutant {label} killed", rc == 1 and "failed" in out.lower(),
                  f"rc={rc} {summary[:140]}")

    failed = [name for name, ok, _ in RESULTS if not ok]
    print(f"\nSUMMARY: {len(RESULTS) - len(failed)} passed, {len(failed)} failed")
    if failed:
        print("FAILED CHECKS: " + "; ".join(failed))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
