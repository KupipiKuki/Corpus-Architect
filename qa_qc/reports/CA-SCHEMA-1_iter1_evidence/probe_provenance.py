import re, pathlib
p = pathlib.Path(r"C:\Git\Dataset Harvester\qa_qc\cycle_log.md")
txt = p.read_text(encoding="utf-8", errors="replace")
print("cycle_log chars:", len(txt))
print()
for needle in ["blockers resolved", "the two §8.1 blockers", "8.1 blockers", "return-for-archival",
               "pass-to-architect", "sandbox", "fraction of", "approved_datasets", "per-dataset"]:
    hits = [m.start() for m in re.finditer(re.escape(needle), txt, flags=re.I)]
    print(f"{needle!r:<28} hits={len(hits)}")
print()
print("--- every line containing 'OWNER DECISION' ---")
for line in txt.splitlines():
    if "OWNER DECISION" in line.upper():
        print("   ", line[:220])
print()
print("--- context around the first 'blockers resolved' match ---")
m = re.search(r"blockers resolved", txt, flags=re.I)
if m:
    print(txt[max(0, m.start()-1500): m.start()+2500])
else:
    print("NOT FOUND")
