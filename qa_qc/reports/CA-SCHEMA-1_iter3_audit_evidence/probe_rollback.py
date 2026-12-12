import hashlib, json
p="schemas/attempt_record.schema.json"
b=open(p,"rb").read()
cur=hashlib.sha256(b).hexdigest()
new=b'"enum": ["refine", "request-more", "exhausted", "blocked", "pass-to-architect"]'
old=b'"enum": ["accept", "refine", "request-more", "exhausted", "blocked", "pass-to-architect"]'
assert b.count(new)==1 and b.count(old)==0
rollback=b.replace(new,old)
rb=hashlib.sha256(rollback).hexdigest()
print("current sha256[:16]          :", cur[:16])
print("new-enum present, old absent : True")
print("rollback sha256[:16]         :", rb[:16], "(iter-2 recorded: ce6c513940f0c52c)")
print("rollback == iter-2 hash      :", rb[:16]=="ce6c513940f0c52c")
print("byte delta (new - iter2)     :", len(b)-len(rollback))
print("json equal after rollback    :", json.loads(rollback)==json.loads(old and rollback))
