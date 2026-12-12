import re, pathlib
base = pathlib.Path("qa_qc/reports/CA-SCHEMA-1_iter1_evidence/base_HARVEST_HANDOFF.md").read_text(encoding="utf-8")
cur  = pathlib.Path("docs/HARVEST_HANDOFF.md").read_text(encoding="utf-8")
for label, txt in (("BASE", base), ("CURRENT", cur)):
    print("="*70); print(label)
    for m in re.finditer(r"exhausted|blocked", txt):
        s = max(0, m.start()-160); e = min(len(txt), m.end()+160)
        print("   ...", txt[s:e].replace("\n"," | "))
        print("   ---")
