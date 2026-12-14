#!/usr/bin/env python
"""Independent QAQC probe for CA-V2-JUDGE (iteration 2).

Run from the repo root:
    python qa_qc/reports/CA-V2-JUDGE_iter2_qa_evidence/probe_judge.py

It is deliberately self-contained and re-derives the claims instead of trusting
the coder's report: battery, EOL, test-integrity AST diff, fenced byte-identity,
deterministic sampling, the strict parser, the J1 failure matrix, the
allow_nan mechanism, and the four J10 mutants on COPIES (plus a pristine
control). Prints PASS/FAIL per check and exits 0 only if everything passes.
"""

from __future__ import annotations

import ast
import copy
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
BASE = "7a568e3"
ITER2_BASE = "1ca668c"
CHANGED = [
    "corpus_architect/__init__.py",
    "corpus_architect/cli.py",
    "corpus_architect/errors.py",
    "corpus_architect/judge.py",
    "corpus_architect/loop.py",
    "pyproject.toml",
    "tests/test_judge.py",
    "tests/test_cli_wrapper.py",
]
FENCED = [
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
]
MUTANTS = [
    ("(a) accepted flip on score<0.5", "corpus_architect/loop.py",
     '        accepted = confidence >= evaluate.CONFIDENCE_GATE and mechanical\n',
     '        accepted = confidence >= evaluate.CONFIDENCE_GATE and mechanical\n'
     '        if suitability_review["score"] is not None and suitability_review["score"] < 0.5:\n'
     '            accepted = False\n',
     "advisory_invariance_judge_score_zero"),
    ("(b) J1 aspect renamed", "corpus_architect/judge.py",
     '"name": "judge_error"', '"name": "judge_failure"', "unconfigured_j1"),
    ("(c) inverted sampling rank", "corpus_architect/judge.py",
     "(_rank_digest(seed, split, index, row), index) for index, row in enumerate(pool)\n        )",
     # A bare genexpr cannot be followed by a keyword arg (SyntaxError); it must
     # be parenthesised, so the mutant stays a VALID program and the pinned test
     # fails on an assertion mismatch, not on a syntax/collection error.
     "((_rank_digest(seed, split, index, row), index) for index, row in enumerate(pool)), reverse=True\n        )",
     "pinned_indices"),
    ("(d) allow_nan=True", "corpus_architect/loop.py",
     "json.dumps(record, indent=2, allow_nan=False)", "json.dumps(record, indent=2, allow_nan=True)",
     "writer_refuses_nan"),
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
        def _strip(self, node: ast.AST) -> ast.AST:
            body = getattr(node, "body", None)
            if (isinstance(body, list) and body and isinstance(body[0], ast.Expr)
                    and isinstance(body[0].value, ast.Constant)
                    and isinstance(body[0].value.value, str)):
                node.body = body[1:] or [ast.Pass()]
            return node

        def visit_FunctionDef(self, node):
            self.generic_visit(node)
            return self._strip(node)

        def visit_AsyncFunctionDef(self, node):
            self.generic_visit(node)
            return self._strip(node)

        def visit_ClassDef(self, node):
            self.generic_visit(node)
            return self._strip(node)

        def visit_Module(self, node):
            self.generic_visit(node)
            return self._strip(node)

    return _Strip().visit(tree)


def functions(src: str) -> dict[str, str]:
    tree = strip_docstrings(ast.parse(src))
    out: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out[node.name] = ast.dump(node, include_attributes=False)
    return out


def j1_shape(review: dict) -> bool:
    return (
        review.get("assessed") is False
        and review.get("judge_model") is None
        and review.get("score") is None
        and review.get("sampled") == []
        and isinstance(review.get("aspects"), list)
        and len(review["aspects"]) == 1
        and review["aspects"][0].get("name") == "judge_error"
        and all(review["aspects"][0].get(k) for k in ("name", "assessment", "evidence"))
        and isinstance(review.get("reviewed_at"), str) and review["reviewed_at"]
    )


REQUEST = {
    "category": "python",
    "intent": "collect python solutions",
    "criteria": [{"id": "C-01", "description": "at least one row", "check": {"type": "min_new_rows", "value": 1}}],
}
JUDGE = {"model": "judge-x", "base_url": "http://127.0.0.1:9/v1", "api_key": "k"}
ROW = {"source_dataset": "org/ds", "sha": "rev1", "header": "h", "full_code": "print(1)", "unit_tests": []}


def write_splits(root: Path) -> None:
    cat = root / "python"
    cat.mkdir(parents=True, exist_ok=True)
    (cat / "train.jsonl").write_text("\n".join(json.dumps(ROW) for _ in range(4)) + "\n", encoding="utf-8")
    (cat / "eval.jsonl").write_text("\n".join(json.dumps(ROW) for _ in range(3)) + "\n", encoding="utf-8")


def main() -> int:
    sys.path.insert(0, str(REPO))
    from corpus_architect import judge as J  # noqa: E402

    # 1 battery
    p = run([sys.executable, "-m", "pytest", "tests", "-q"])
    tail = (p.stdout.strip().splitlines() or [""])[-1]
    check("pytest suite", p.returncode == 0 and "passed" in tail, tail)

    p = run([sys.executable, "-m", "pyflakes", "corpus_architect", "tests"])
    check("pyflakes", p.returncode == 0 and not p.stdout.strip(), f"exit={p.returncode}")

    p = run([sys.executable, "-m", "corpus_architect", "--version"])
    check("version 0.5.0", p.returncode == 0 and p.stdout.strip().endswith("0.5.0"), p.stdout.strip())

    p = run([sys.executable, "-c",
             "import json,jsonschema;"
             "[jsonschema.Draft202012Validator.check_schema(json.load(open(f,encoding='utf-8')))"
             " for f in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']];"
             "print('ok')"])
    check("schemas compile", p.returncode == 0 and p.stdout.strip() == "ok")

    # 2 EOL
    bad = {rel: (REPO / rel).read_bytes().count(b"\r") for rel in CHANGED if (REPO / rel).exists()}
    check("EOL CR=0", all(v == 0 for v in bad.values()), str({k: v for k, v in bad.items() if v}))

    # 3 fenced byte-identity
    p = git("diff", BASE, "--", "schemas")
    check("schemas byte-identical", p.returncode == 0 and not p.stdout.strip())
    p = git("diff", BASE, "--", *FENCED)
    check("fenced files byte-identical", p.returncode == 0 and not p.stdout.strip(),
          p.stdout.strip()[:200])

    # 4 test integrity (AST, docstrings stripped)
    base_src = git("show", f"{BASE}:tests/test_cli_wrapper.py").stdout
    cur_src = (REPO / "tests/test_cli_wrapper.py").read_text(encoding="utf-8")
    bf, cf = functions(base_src), functions(cur_src)
    removed = sorted(set(bf) - set(cf))
    changed = sorted(n for n in set(bf) & set(cf) if bf[n] != cf[n])
    added = sorted(set(cf) - set(bf))
    check("no test removed/changed in test_cli_wrapper.py", not removed and not changed,
          f"removed={removed} changed={changed} added={len(added)}")
    exists_at_base = git("cat-file", "-e", f"{BASE}:tests/test_judge.py").returncode == 0
    check("test_judge.py is new", not exists_at_base)

    # 5 deterministic sampling, independently recomputed
    train = [{"source_dataset": f"d{i % 3}/x", "sha": f"s{i % 2}"} for i in range(6)]
    evals = [{"source_dataset": f"d{i % 2}/y", "sha": f"s{i % 2}"} for i in range(4)]

    def rank(seed: int, split: str, idx: int, row: dict) -> str:
        key = f"{seed}\x00{split}\x00{idx}\x00{row.get('source_dataset','')}\x00{row.get('sha','')}"
        return hashlib.sha256(key.encode("utf-8")).hexdigest()

    def expected(seed: int) -> list[tuple[str, int]]:
        out = []
        for split, pool, k in (("train", train, 3), ("eval", evals, 2)):
            ranked = sorted((rank(seed, split, i, r), i) for i, r in enumerate(pool))
            out += [(split, i) for _, i in ranked[: min(k, len(pool))]]
        return out

    chosen = J.sample_records(train, evals, seed=0)
    got = [(c["split"], next(i for i, r in enumerate(train if c["split"] == "train" else evals) if r is c["row"]))
           for c in chosen]
    check("sampling matches independent rank (seed 0)", got == expected(0), f"got={got} want={expected(0)}")
    check("same seed identical", J.sample_records(train, evals, seed=0) == chosen)
    check("different seed differs", J.sample_records(train, evals, seed=1) != chosen)
    short = J.sample_records(train[:2], [], seed=0)
    check("no cross-split padding", len(short) == 2 and all(c["split"] == "train" for c in short))

    # 6 strict parser
    bad_payloads = [
        "not json", "[]", '{"aspects": []}', '{"score": NaN, "aspects": []}',
        '{"score": Infinity, "aspects": []}', '{"score": true, "aspects": []}',
        '{"score": 1.01, "aspects": []}', '{"score": -0.1, "aspects": []}',
        '{"score": 0.5, "aspects": []}',
        '{"score": 0.5, "aspects": [{"name": "a"}]}',
    ]
    rejected = all(_raises(lambda t=t: J.parse_judgement(t)) for t in bad_payloads)
    check("parser rejects all bad payloads", rejected)
    good = J.parse_judgement('{"score": 0.4, "aspects": [{"name":"r","assessment":"ok","evidence":"e"}], "extra": 1}')
    check("parser accepts valid + ignores extra top-level", good["score"] == 0.4 and len(good["aspects"]) == 1)

    # 7 J1 failure matrix + success
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        sentinel = lambda cfg, msgs: (_ for _ in ()).throw(AssertionError("caller must not run"))
        r_none = J.review_attempt(REQUEST, root, None, caller=sentinel)
        check("unconfigured -> J1, caller never invoked", j1_shape(r_none))
        r_empty = J.review_attempt(REQUEST, root, JUDGE, caller=sentinel)
        check("zero rows -> J1, caller never invoked", j1_shape(r_empty))
        write_splits(root)
        r_raise = J.review_attempt(REQUEST, root, JUDGE, caller=lambda c, m: (_ for _ in ()).throw(RuntimeError("boom")))
        check("caller raises -> J1", j1_shape(r_raise))
        r_garbage = J.review_attempt(REQUEST, root, JUDGE, caller=lambda c, m: "not json")
        check("garbage payload -> J1", j1_shape(r_garbage))
        r_ok = J.review_attempt(
            REQUEST, root, JUDGE,
            caller=lambda c, m: json.dumps({"score": 0.4, "aspects": [{"name": "r", "assessment": "ok", "evidence": "e"}]}),
        )
        ok = (r_ok["assessed"] is True and r_ok["judge_model"] == "judge-x"
              and r_ok["score"] == 0.4 and r_ok["sampled"] == ["org/ds"] and r_ok["reviewed_at"])
        check("success -> assessed true, model id only, sampled", ok)
        (root / "python" / "train.jsonl").write_text("{bad json\n", encoding="utf-8")
        r_corrupt = J.review_attempt(REQUEST, root, JUDGE, caller=sentinel)
        check("corrupt split -> J1 (iter2), caller never invoked", j1_shape(r_corrupt))

        # schema-validate every produced review (wrap in the valid record fixture)
        fixture = json.loads((REPO / "tests/fixtures/valid_attempt_record.json").read_text(encoding="utf-8"))
        import jsonschema
        schema = json.loads((REPO / "schemas/attempt_record.schema.json").read_text(encoding="utf-8"))
        validator = jsonschema.Draft202012Validator(schema)
        valid = True
        for review in (r_none, r_empty, r_raise, r_garbage, r_ok, r_corrupt):
            rec = copy.deepcopy(fixture)
            rec["suitability_review"] = review
            valid = valid and not list(validator.iter_errors(rec))
        check("every review shape is schema-valid", valid)

    # 8 allow_nan mechanism
    check("allow_nan=False refuses NaN", _raises(lambda: json.dumps({"x": float("nan")}, allow_nan=False)))
    check("allow_nan=True emits NaN", "NaN" in json.dumps({"x": float("nan")}, allow_nan=True))

    # 9 mutants on copies + pristine control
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
        control_codes = [run_target(control, selector)[0] for *_, selector in MUTANTS]
        check("pristine control passes all four kill tests", all(rc == 0 for rc in control_codes),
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
            # A mutation must stay a VALID program; a syntax/collection error is a
            # probe defect, not a kill (QAQC iteration-2 finding).
            if not compiles(target):
                check(f"mutant {label} killed", False, "mutation produced a SyntaxError (probe defect)")
                continue
            rc, out = run_target(dest, selector)
            # pytest exit 1 == the targeted tests ran and FAILED. Exit 2/3/4/5
            # (collection error, internal error, usage error, no tests collected)
            # is NOT a valid kill.
            summary = next((ln.strip() for ln in out.splitlines() if "failed" in ln.lower()), "")
            check(f"mutant {label} killed", rc == 1 and "failed" in out.lower(),
                  f"rc={rc} {summary[:140]}")

    failed = [name for name, ok, _ in RESULTS if not ok]
    print(f"\nSUMMARY: {len(RESULTS) - len(failed)} passed, {len(failed)} failed")
    if failed:
        print("FAILED CHECKS: " + "; ".join(failed))
    return 1 if failed else 0


def _raises(fn) -> bool:
    try:
        fn()
    except Exception:
        return True
    return False


if __name__ == "__main__":
    raise SystemExit(main())
