import hashlib, sys, tempfile
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from corpus_architect import loop
req = {
    "request_id": "REQ-PROBE-0001",
    "criteria": [
        {"id": "C-01", "description": "The package adds at least 200 new rows.",
         "check": {"type": "min_new_rows", "value": 200}},
        {"id": "C-02", "description": "Duplicate ratio stays at or below 0.5.",
         "check": {"type": "max_dup_ratio", "value": 0.5}},
        {"id": "C-03", "description": "Hugging Face and Kaggle must both be among the providers.",
         "check": {"type": "require_providers", "providers": ["huggingface", "kaggle"]}},
    ],
}
with tempfile.TemporaryDirectory() as d:
    (Path(d) / "attempt-1").mkdir(parents=True)
    out = loop.write_protocol(req, Path(d) / "attempt-1")
    data = out.read_bytes()
    print(sys.argv[1])
    print("  bytes=%d sha256=%s" % (len(data), hashlib.sha256(data).hexdigest()))
    print("  ---- persisted qaqc_protocol.md ----")
    print(data.decode("utf-8"))
