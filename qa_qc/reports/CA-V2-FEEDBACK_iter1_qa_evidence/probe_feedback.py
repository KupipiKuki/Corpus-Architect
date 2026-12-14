#!/usr/bin/env python
"""Independent QAQC probe for CA-V2-FEEDBACK (iteration 1).

Run from the repo root:
    python qa_qc/reports/CA-V2-FEEDBACK_iter1_qa_evidence/probe_feedback.py

Re-derives the lessons summary independently, checks the CLI's read-only contract,
the fences/EOL/test integrity, and re-runs the three F4 mutants on COPIES (plus a
pristine control). Prints PASS/FAIL per check; exits 0 only if everything passes.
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
BASE = "51474ee"
LIVE_DIR = REPO / "attempts" / "REQ-2026-12-12-001"
CHANGED = [
    "corpus_architect/__init__.py",
    "corpus_architect/cli.py",
    "corpus_architect/errors.py",
    "corpus_architect/feedback.py",
    "pyproject.toml",
    "tests/test_feedback.py",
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
    "corpus_architect/loop.py",
    "corpus_architect/judge.py",
    "corpus_architect/refine.py",
    "corpus_architect/evaluate.py",
    "corpus_architect/runner.py",
    "corpus_architect/configgen.py",
    "corpus_architect/request.py",
]
MUTANTS = [
    ("(a) flat outcome counts", "corpus_architect/feedback.py",
     "            outcome_counts[outcome] = outcome_counts.get(outcome, 0) + 1",
     "            outcome_counts[outcome] = attempts",
     "test_summarize_counts_over_synthetic_corpus"),
    ("(b) no malformed count", "corpus_architect/feedback.py",
     "            malformed += 1\n            continue\n        if not isinstance(data, dict):\n            malformed += 1\n            continue",
     "            pass\n            continue\n        if not isinstance(data, dict):\n            pass\n            continue",
     "test_load_counts_malformed_lines"),
    ("(c) no reference-only footer", "corpus_architect/feedback.py",
     '    lines += [\n        "",\n        _REFERENCE_FOOTER,\n    ]',
     '    lines += [\n        "",\n    ]',
     "test_render_markdown_deterministic_with_exact_footer"),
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


def snapshot(root: Path) -> dict[str, str]:
    return {
        str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*")) if p.is_file()
    }


CORPUS = [
    {"request_id": "REQ-A", "attempt": 1, "ask": {"category": "python"},
     "verdict": {"confidence": 0.5, "criteria": {"C-01": True, "C-02": False}},
     "outcome": "refine", "approved_datasets": ["a/x"],
     "excluded_datasets": [{"dataset_id": "b/y", "reason": "REVIEW"}],
     "refine": {"proposed": True, "rationale": "r", "reason": None}},
    {"request_id": "REQ-A", "attempt": 2, "ask": {"category": "python"},
     "verdict": {"confidence": 0.75, "criteria": {"C-01": True}},
     "outcome": "pass-to-architect", "approved_datasets": ["a/x", "c/z"],
     "excluded_datasets": [{"dataset_id": "d/w", "reason": "BLOCKED"}],
     "refine": {"proposed": False, "rationale": None, "reason": "cap"}},
    {"request_id": "REQ-A", "attempt": 3, "ask": {"category": "science"},
     "verdict": {"confidence": 0.25, "criteria": {"C-02": False}},
     "outcome": "request-more", "approved_datasets": [], "excluded_datasets": []},
]


def main() -> int:
    sys.path.insert(0, str(REPO))
    from corpus_architect import feedback as F  # noqa: E402
    from corpus_architect import loop  # noqa: E402

    # 1 battery
    p = run([sys.executable, "-m", "pytest", "tests", "-q"])
    tail = (p.stdout.strip().splitlines() or [""])[-1]
    check("pytest suite", p.returncode == 0 and "323 passed" in tail, tail)
    p = run([sys.executable, "-m", "pyflakes", "corpus_architect", "tests"])
    check("pyflakes", p.returncode == 0 and not p.stdout.strip(), f"exit={p.returncode}")
    p = run([sys.executable, "-m", "corpus_architect", "--version"])
    check("version 0.7.0", p.returncode == 0 and p.stdout.strip().endswith("0.7.0"), p.stdout.strip())
    p = run([sys.executable, "-c",
             "import json,jsonschema;"
             "[jsonschema.Draft202012Validator.check_schema(json.load(open(f,encoding='utf-8')))"
             " for f in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']];"
             "print('ok')"])
    check("schemas compile", p.returncode == 0 and p.stdout.strip() == "ok")

    # 2 EOL + fences + test integrity
    bad = {rel: (REPO / rel).read_bytes().count(b"\r") for rel in CHANGED if (REPO / rel).exists()}
    check("EOL CR=0", all(v == 0 for v in bad.values()), str({k: v for k, v in bad.items() if v}))
    p = git("diff", BASE, "--", *FENCED)
    check("fenced files byte-identical", p.returncode == 0 and not p.stdout.strip(), p.stdout.strip()[:200])
    base_wrap = git("show", f"{BASE}:tests/test_cli_wrapper.py").stdout
    cur_wrap = (REPO / "tests/test_cli_wrapper.py").read_text(encoding="utf-8")
    check("test_cli_wrapper.py unchanged", functions(base_wrap) == functions(cur_wrap))
    check("test_feedback.py is new", git("cat-file", "-e", f"{BASE}:tests/test_feedback.py").returncode != 0)
    check("LESSONS_FILENAME pin", F.LESSONS_FILENAME == loop.LESSONS_FILENAME == "lessons_learned.jsonl")

    # 3 load_lessons
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        check("missing lessons file -> ([],0)", F.load_lessons(d) == ([], 0))
        try:
            F.load_lessons(d / "nope")
            check("missing dir -> FeedbackError", False)
        except Exception as exc:  # noqa: BLE001
            from corpus_architect.errors import FeedbackError
            check("missing dir -> FeedbackError", isinstance(exc, FeedbackError))
        ld = Path(td) / "mixed"
        ld.mkdir()
        (ld / "lessons_learned.jsonl").write_text(
            '\n{"request_id": "R"}\nnot json\n[1,2]\n\n', encoding="utf-8")
        entries, malformed = F.load_lessons(ld)
        check("blank skipped, malformed counted", entries == [{"request_id": "R"}] and malformed == 2,
              f"entries={entries} malformed={malformed}")

    # 4 summarize
    s = F.summarize_lessons(copy.deepcopy(CORPUS), malformed=2)
    ok = (
        s["request_id"] == "REQ-A" and s["attempts"] == 3
        and s["outcomes"] == {"pass-to-architect": 1, "refine": 1, "request-more": 1}
        and s["categories"]["python"]["attempts"] == 2
        and s["categories"]["python"]["outcomes"] == {"pass-to-architect": 1, "refine": 1}
        and s["categories"]["science"]["outcomes"] == {"request-more": 1}
        and s["criteria"]["C-01"] == {"satisfied": 2, "failed": 0}
        and s["criteria"]["C-02"] == {"satisfied": 0, "failed": 2}
        and s["confidence"] == {"min": 0.25, "max": 0.75, "last": 0.25}
        and s["approved_datasets"] == ["a/x", "c/z"]
        and s["excluded"] == {"BLOCKED": 1, "REVIEW": 1}
        and s["refine"] == {"proposed": 1, "skipped": 1, "reasons": {"cap": 1}}
        and s["malformed"] == 2
    )
    check("summarize counts (outcomes/categories/criteria/confidence/approved/excluded/refine)", ok,
          json.dumps(s, sort_keys=True)[:300])
    no_refine = F.summarize_lessons([{"outcome": "request-more"}])
    check("refine is None when absent", no_refine["refine"] is None)
    no_conf = F.summarize_lessons([{"outcome": "request-more"}])
    check("confidence is None when absent", no_conf["confidence"] is None)
    partial = F.summarize_lessons([{}, {"ask": "x"}, {"verdict": None}])
    check("partial entries never crash", partial["attempts"] == 3 and partial["outcomes"] == {})

    # 5 render
    md1 = F.render_markdown(s)
    md2 = F.render_markdown(s)
    last = md1.rstrip("\n").splitlines()[-1]
    check("markdown deterministic + exact footer",
          md1 == md2 and last == "_Reference only — this summary does not change category selection (CA-V2-FEEDBACK)._",
          last)
    check("json round-trip", json.loads(F.render_json(s)) == s)

    # 6 CLI + read-only live smoke
    with tempfile.TemporaryDirectory() as td:
        d = Path(td) / "req"
        d.mkdir()
        (d / "lessons_learned.jsonl").write_text(
            "\n".join(json.dumps(e, ensure_ascii=False) for e in CORPUS) + "\n", encoding="utf-8")
        before = snapshot(d)
        p = run([sys.executable, "-m", "corpus_architect", "lessons", "--request-dir", str(d)])
        after = snapshot(d)
        check("CLI md exit 0 + header/footer",
              p.returncode == 0 and p.stdout.startswith("# Lessons summary")
              and "_Reference only" in p.stdout.splitlines()[-1], (p.stdout.splitlines() or [""])[0])
        check("CLI md writes nothing", before == after)
        pj = run([sys.executable, "-m", "corpus_architect", "lessons", "--request-dir", str(d), "--format", "json"])
        check("CLI json exit 0 + parses", pj.returncode == 0 and json.loads(pj.stdout)["attempts"] == 3)
        pm = run([sys.executable, "-m", "corpus_architect", "lessons", "--request-dir", str(d / "missing")])
        err = (pm.stderr or "").strip()
        check("CLI missing dir exit 1, one bounded line",
              pm.returncode == 1 and err.count("\n") == 0 and err.startswith("error:") and "Traceback" not in err,
              err)
    live_before = snapshot(LIVE_DIR)
    pl = run([sys.executable, "-m", "corpus_architect", "lessons", "--request-dir", str(LIVE_DIR), "--format", "json"])
    live_after = snapshot(LIVE_DIR)
    check("live summary read-only", pl.returncode == 0 and live_before == live_after
          and json.loads(pl.stdout)["attempts"] >= 1, f"attempts={json.loads(pl.stdout)['attempts'] if pl.returncode == 0 else '?'}")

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
