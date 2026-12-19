import hashlib,json,shutil,subprocess,sys,tempfile
from pathlib import Path
root=Path.cwd(); live=root/'attempts'/'REQ-2026-12-15-001'/'attempt-1'
with tempfile.TemporaryDirectory(prefix='iter2_archival_trace_') as temp:
    case=Path(temp)/'case'; att=case/'attempts'/'REQ-2026-12-15-001'/'attempt-1'; shutil.copytree(live,att)
    record_bytes=(att/'attempt_record.json').read_bytes(); rec=json.loads(record_bytes)
    seal={'schema_version':1,'request_id':rec['request_id'],'attempt':rec['attempt'],'sealed_at':'2026-12-19T00:00:00Z','outcome':rec['outcome'],'terminal':True,'record_sha256':hashlib.sha256(record_bytes).hexdigest(),'payload_sha256':hashlib.sha256(json.dumps(rec['handoff'],sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()).hexdigest(),'record_path':'attempt-1/attempt_record.json'}
    (att/'attempt_seal.json').write_text(json.dumps(seal,indent=2)+'\n',encoding='utf-8')
    req=case/'attempts'/'REQ-2026-12-15-001'
    cmd=[sys.executable,'-m','corpus_architect','decide','--request-dir',str(req),'--attempt','1','--decision','return-for-archival','--actor','qa-iter2','--format','json']
    env=__import__('os').environ.copy(); env['PYTHONPATH']=str(root)
    a=subprocess.run(cmd,cwd=case,capture_output=True,text=True,env=env); d=json.loads(a.stdout)
    out=Path(d['ack']['envelope_path']); side=att/'architect_decision.json'; ack=att/'architect_decision.ack.json'; snap={p:p.read_bytes() for p in (side,out,ack,att/'attempt_record.json',att/'attempt_seal.json')}
    b=subprocess.run(cmd,cwd=case,capture_output=True,text=True,env=env); e=json.loads(b.stdout)
    hashes_ok=all(hashlib.sha256((att/pin['path'].split('attempt-1/',1)[-1]).read_bytes()).hexdigest()==pin['sha256'] for k,pin in d['disposition']['package'].items() if k in ('manifest','export_report','protocol'))
    print(f"ARCHIVAL CLI TRACE: rc1={a.returncode} rc2={b.returncode} decision={d['ack']['decision']} destination={d['ack']['destination']} approved={d['disposition']['approved_datasets']} package_hashes_recomputed={hashes_ok} ack_hashes_match={d['ack']['disposition_sha256']==hashlib.sha256(side.read_bytes()).hexdigest() and d['ack']['envelope_sha256']==hashlib.sha256(out.read_bytes()).hexdigest()}")
    print(f"ARCHIVAL REPLAY: replayed={e['replayed']} ack_identical={e['ack']==d['ack']} all_artifact_bytes_unchanged={all(p.read_bytes()==v for p,v in snap.items())}")

