import json, re
from pathlib import Path
from jsonschema import Draft202012Validator
ROOT = Path(r"C:\Git\Corpus Architect")
SCHEMA = json.loads((ROOT/"schemas"/"attempt_record.schema.json").read_text(encoding="utf-8"))
REC = json.loads((ROOT/"tests"/"fixtures"/"valid_attempt_record.json").read_text(encoding="utf-8"))
GATE=0.75; V=Draft202012Validator(SCHEMA)
print("=== A. iter-2 escape probe: confidence X + outcome accept ===")
enum=SCHEMA["properties"]["outcome"]["enum"]
print("enum:",enum,"| accept in:", "accept" in enum)
for conf in (0.0,0.5,0.74,0.75,0.9,1.0):
    d=json.loads(json.dumps(REC)); d["verdict"]["confidence"]=conf; d["outcome"]="accept"
    errs=list(V.iter_errors(d)); print(f"  conf={conf:<5} accept -> errors={len(errs)} {[(e.validator,tuple(e.absolute_path)) for e in errs][:1]}")
print("\n=== B. full-enum sweep at conf=1.0 ===")
def routes(rec):
    c=rec["verdict"]["confidence"]; o=rec["outcome"]
    return (o=="pass-to-architect") if c>=GATE else (o in {"refine","request-more","exhausted","blocked"})
for o in sorted(enum):
    d=json.loads(json.dumps(REC)); d["verdict"]["confidence"]=1.0; d["outcome"]=o
    print(f"  conf=1.0 outcome={o:<18} schema_errors={len(list(V.iter_errors(d)))} gate_legal={routes(d)}")
print("\n=== D. standalone accept occurrences ===")
for name in ("HARVEST_HANDOFF.md","CONTRACT.md"):
    txt=(ROOT/"docs"/name).read_text(encoding="utf-8").split("\n")
    print(f"  {name}:")
    for i,line in enumerate(txt,1):
        for m in re.finditer(r"\baccept\b", line):
            print(f"    :{i}: ...{line[max(0,m.start()-18):m.end()+22].strip()}...")
print("\n=== E. inverse phrase scan ===")
for p in ("regardless of confidence","irrespective of confidence","independent of confidence","no matter the confidence"):
    a=(ROOT/"docs"/"HARVEST_HANDOFF.md").read_text(encoding="utf-8").lower().count(p)
    b=(ROOT/"docs"/"CONTRACT.md").read_text(encoding="utf-8").lower().count(p)
    print(f"  {p!r}: HANDOFF={a} CONTRACT={b}")
