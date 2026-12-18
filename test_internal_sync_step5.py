"""offline test for Step 5 (internal_sync.py): python test_internal_sync_step5.py  - fake Firestore, no network, writes no files"""
import json, io, datetime as dt, urllib.request, internal_sync as S
def U(y,mo,d,h=0,mi=0): return int(dt.datetime(y,mo,d,h,mi,tzinfo=dt.timezone.utc).timestamp()*1000)
ok=bad=0
def t(n,c):
    global ok,bad
    if c: ok+=1
    else: bad+=1; print("FAIL",n)
# ---- needed_months around the cycle
nm=lambda *a:S.needed_months(U(*a))
t("dec19 running+registering", nm(2026,12,19)==[(2026,12),(2027,1)])
t("dec12 11:59: nov kept 3 days after its end, dec running, jan registration (opens 12:00)", nm(2026,12,12,11,59)==[(2026,11),(2026,12),(2027,1)])
t("dec10: nov still running, dec registering, jan not open yet", nm(2026,12,10)==[(2026,11),(2026,12)])
t("dec11 12:01 nov kept 3 days for last results", nm(2026,12,11,12,1)==[(2026,11),(2026,12),(2027,1)])
t("dec14 11:59 nov kept", (2026,11) in nm(2026,12,14,11,59))
t("dec14 12:01 nov dropped", (2026,11) not in nm(2026,12,14,12,1))
t("jan1 year change", nm(2027,1,1)==[(2026,12),(2027,1)] or nm(2027,1,1)==[(2026,12),(2027,1),(2027,2)])
t("never more than 3 months", all(len(S.needed_months(U(2026,12,1)+i*3600000*7))<=3 for i in range(0,24*30//7)))
# ---- fake Firestore (runQuery with filters, order, startAt, limit)
def mk(name,y,m,**f):
    fl={"clanTag":{"stringValue":"#C%s"%name},"clanName":{"stringValue":"n"+name},"y":{"integerValue":str(y)},"m":{"integerValue":str(m)}}
    sq=[{"mapValue":{"fields":{"n":{"stringValue":"S%d"%i},"c":{"stringValue":""},"m":{"arrayValue":{"values":[{"mapValue":{"fields":{"t":{"stringValue":"#P%s_%d_%d"%(name,i,j)},"n":{"stringValue":"x"}}}} for j in range(5)]}}}}} for i in range(4)]
    fl["squads"]={"arrayValue":{"values":sq}}
    return {"name":"projects/p/databases/(default)/documents/internalWatch/"+name,"fields":fl}
DB={"internalWatch":[], "internalSubs":[]}
for i in range(650): DB["internalWatch"].append(mk("A%04d"%i,2026,12))  # >300 docs in one month
for i in range(40):  DB["internalWatch"].append(mk("B%04d"%i,2027,1))
for i in range(200): DB["internalWatch"].append(mk("O%04d"%i,2026,6))   # old months, must not be read
for i in range(300): DB["internalWatch"].append(mk("Q%04d"%i,2026,9))
for i,(tid,when) in enumerate([("A0001_202612",U(2026,12,15)),("A0002_202606",U(2026,6,20)),("B0001_202701",U(2026,12,16))]):
    DB["internalSubs"].append({"name":"projects/p/databases/(default)/documents/internalSubs/s%d"%i,"fields":{"tid":{"stringValue":tid},"at":{"timestampValue":dt.datetime.fromtimestamp(when/1000,dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.123Z")},"team":{"integerValue":"0"},"out":{"stringValue":"#A"},"in":{"stringValue":"#B"}}})
reads=[0]; reqs=[]
def getv(d,fp): return d["fields"].get(fp) if fp!="__name__" else {"referenceValue":d["name"]}
def key(v): return next(iter(v.values())) if "integerValue" not in v else int(v["integerValue"])
def fake(req,timeout=0):
    q=json.loads(req.data)["structuredQuery"]; reqs.append(q); coll=q["from"][0]["collectionId"]; docs=list(DB[coll])
    def match(d,f):
        if "compositeFilter" in f: return all(match(d,x) for x in f["compositeFilter"]["filters"])
        ff=f["fieldFilter"]; v=d["fields"].get(ff["field"]["fieldPath"]); 
        if v is None: return False
        a,b=key(v),key(ff["value"])
        return a==b if ff["op"]=="EQUAL" else a>=b
    docs=[d for d in docs if match(d,q["where"])]
    by=[o["field"]["fieldPath"] for o in q["orderBy"]]
    assert by[-1]=="__name__"
    docs.sort(key=lambda d:tuple(key(getv(d,f)) for f in by))
    if "startAt" in q:
        cur=[key(v) for v in q["startAt"]["values"]]; assert len(cur)==len(by)
        docs=[d for d in docs if tuple(key(getv(d,f)) for f in by)>tuple(cur)]
    docs=docs[:q["limit"]]; reads[0]+=len(docs)
    body=json.dumps([{"document":d,"readTime":"x"} for d in docs] or [{"readTime":"x"}]).encode()
    return io.BytesIO(body)
urllib.request.urlopen=fake
S.project_id = lambda: "p"        # no config.js needed
now=U(2026,12,19)
ws=S.watch(now)
ids={w["id"] for w in ws}
t("pagination: all 650 Dec docs", sum(1 for i in ids if i.startswith("A"))==650)
t("Jan docs read", sum(1 for i in ids if i.startswith("B"))==40)
t("old months not read", not any(i[0] in "OQ" for i in ids))
t("reads = 650+40 (+0 empty probes)", reads[0]==690)
t("Dec query paged 3x", sum(1 for q in reqs if q["limit"]==300)>=4)   # 650 -> 3 calls (300,300,50) + Jan 1 call
r0=reads[0]; sb=S.subs(now)
t("subs: June sub not read", [s["tid"] for s in sb]==["A0001_202612","B0001_202701"])
t("subs reads 2", reads[0]-r0==2)
t("sub at parsed to ms and sorted", sb[0]["at"]==U(2026,12,15) and sb[0]["at"]<sb[1]["at"])
# failure -> None (main keeps files)
def boom(req,timeout=0): raise OSError("net down")
urllib.request.urlopen=boom
t("watch None on error", S.watch(now) is None and S.subs(now) is None)
print("pass",ok,"fail",bad)
