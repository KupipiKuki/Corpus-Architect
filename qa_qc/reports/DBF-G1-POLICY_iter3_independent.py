from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import yaml
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from corpus_architect import license_policy as lp
from corpus_architect.errors import LicensePolicyError

BASE = {"snapshot_id":"OWN-QA", "scope":"private-internal", "approved_by":"owner", "approved_at":"2026-12-17", "approval_reference":"qa", "entries":[]}
def ent(ds="org/a", rev="a"*40, decision="allow"):
    return {"dataset_id":ds,"category":"python","revision":rev,"decision":decision,"reviewer":"owner","rationale":"qa","evidence_reference":"qa"}
def contributor(ds="org/a", rev="a"*40):
    return {"dataset_id":ds,"category":"python","revision":rev,"verdict":"REVIEW","reason":"LICENSE_MISSING"}
with TemporaryDirectory() as td:
    p=Path(td)/"snapshot.yaml"
    p.write_text(yaml.safe_dump({**BASE,"entries":[ent(),ent(decision="block")]},sort_keys=False),encoding="utf-8")
    try:
        lp.load_policy_snapshot(p)
        raise AssertionError("duplicate snapshot unexpectedly loaded")
    except LicensePolicyError as e:
        assert "duplicate entry key" in str(e) and "\n" not in str(e) and len(str(e)) <= 400
        print(f"PASS own duplicate-key: {type(e).__name__}, single-line <=400: {e}")
    for label, ds, rev in [("case-differing", "ORG/A", "a"*40), ("valid-absent-revision", "org/a", "c"*40)]:
        p.write_text(yaml.safe_dump({**BASE,"entries":[ent(ds,rev)]},sort_keys=False),encoding="utf-8")
        policy=lp.load_policy_snapshot(p)
        calls=[]
        old=lp.runner.decide_license
        lp.runner.decide_license=lambda *args, **kwargs: calls.append(args) or {"exit_code":0}
        try:
            outcomes=lp.match_and_apply("unused-harvester","unused-config",policy,[contributor()],[])
        finally:
            lp.runner.decide_license=old
        assert outcomes[0]["outcome"] == "unmatched" and outcomes[0]["cli_exit_code"] is None and calls == []
        print("PASS own {}: outcome={}, cli_exit_code=None, runner_calls=0".format(label, outcomes[0]["outcome"]))
