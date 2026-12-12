import re, pathlib
base = pathlib.Path("qa_qc/reports/CA-SCHEMA-1_iter1_evidence/base_HARVEST_HANDOFF.md").read_text(encoding="utf-8")
cur  = pathlib.Path("docs/HARVEST_HANDOFF.md").read_text(encoding="utf-8")
for term in ["train_rows", "eval_rows", "duplicates_skipped", "duplicate_sources", "provider"]:
    print("="*70); print("TERM:", term)
    for label, txt in (("BASE", base), ("CURRENT", cur)):
        for m in re.finditer(re.escape(term), txt):
            s = max(0, m.start()-170); e = min(len(txt), m.end()+170)
            ctx = txt[s:e].replace("\n", " | ")
            print(f"  [{label}] ...{ctx}...")
