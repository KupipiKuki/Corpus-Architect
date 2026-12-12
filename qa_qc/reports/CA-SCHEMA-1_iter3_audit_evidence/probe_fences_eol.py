import hashlib, pathlib
ROOT=pathlib.Path(".")
# iteration-2 recorded hashes (from QAQC iter2 report §4.7 / coder iter3 §5.2)
baseline={
 "schemas/harvest_request.schema.json":"075f28e74a97603d",
 "pyproject.toml":"0a8a1681b1141d66",
 ".github/workflows/ci.yml":"b4f73330e06271f1",
 ".gitignore":"572cde6dcb336c7a",
 "tests/fixtures/valid_request.json":"e1b94110d43a6dfb",
 "tests/fixtures/valid_attempt_record.json":"99983df65260e0da",
 "README.md":"7b9aed8fa23d8a6f",
 "LICENSE":"1eb85fc97224598d",
 ".gitattributes":"0a84e88e3b9f7698",
 "docs/CONTRACT.md":"92b76a315d160098",
}
print("== FENCES (sha256[:16] vs iteration-2 baseline) ==")
allok=True
for f,h in baseline.items():
    b=pathlib.Path(f).read_bytes(); got=hashlib.sha256(b).hexdigest()[:16]
    ok=(got==h); allok=allok and ok
    print(f"  {'OK ' if ok else 'VIOL'} {f:<45} {got} (exp {h}) {len(b)}B")
print("ALL FENCES:", "CLEAN" if allok else "VIOLATION")
print("\n== EOL (iteration-3 task files) ==")
for f in ["docs/HARVEST_HANDOFF.md","schemas/attempt_record.schema.json","tests/test_schemas.py","tests/fixtures/valid_attempt_record_below_gate.json"]:
    b=pathlib.Path(f).read_bytes(); cr=b.count(b"\r"); bom=b[:3]==b"\xef\xbb\xbf"
    print(f"  {f:<52} bytes={len(b):>6} CR={cr} BOM={bom} endLF={b.endswith(b(chr(10)) if False else b'\n')}")
