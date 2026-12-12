import csv, json, math, pathlib, sys
root=pathlib.Path(sys.argv[1])
full="N,T0,G0,T1A,G1A,S4A,S2A,S1A,S4H,S2H,S1H,S4J,S2J,S1J".split(",")
control="N,T0,G0,T1A,G1A,S4H,S2H,S1H".split(",")
densities=["d16","d64","d256","d1024","d4096"]
controls=["rareWide","absentTag","absentType"]
holdouts=["uniform1024","cluster1024"]
expected={}
for s in densities: expected[s]={(s,a,g,w) for a in full for g in ["tiny","mixed"] for w in ["queryHeavy","balanced","mutationHeavy"]}|{(s,a,"mixed","noQuery") for a in full}
for s in controls: expected[s]={(s,a,"mixed",w) for a in control for w in ["queryHeavy","balanced","mutationHeavy","noQuery"]}
for s in holdouts: expected[s]={(s,a,g,w) for a in full for g in ["tiny","mixed"] for w in ["queryHeavy","balanced"]}
digest=(root/"ir078c0b7c2b3-packaged"/"SHA256SUMS").read_text().split()[0]
rows=[]; audit_rows=[]
for s,keys in expected.items():
    folder=root/f"ir078c0b7c2b3-{s}"
    assert (folder/"SHA256SUMS").read_text().split()[0]==digest
    observed={}
    for p in folder.glob("timing*.json"):
        for row in json.loads(p.read_text()):
            params=row["params"];key=tuple(params[k] for k in ["scenario","structure","geometry","workload"])
            assert key not in observed and key in keys,key
            metric=row["primaryMetric"];raw=metric["rawData"]
            assert row["forks"]==3 and len(raw)==3 and all(len(f)==5 and all(math.isfinite(v) and v>0 for v in f) for f in raw),key
            assert metric["scoreUnit"]=="ns/op" and math.isfinite(metric["score"]) and metric["score"]>0,key
            observed[key]=row
    assert set(observed)==keys,(s,len(observed),len(keys))
    audits={}
    for p in folder.glob("audit*.csv"):
        with p.open() as f:
            for row in csv.DictReader(f):
                key=tuple(row[k] for k in ["scenario","structure","geometry","workload"])
                assert key not in audits and key in keys,key
                audits[key]=row
    assert set(audits)==keys,(s,len(audits),len(keys))
    for key,row in observed.items():
        a=audits[key];baseline=audits[(s,"N",key[2],key[3])]
        for field in ["queries","tagChanges","moves","within","crossSection","cross4","cross2","cross1","adds","removes","first","unlimited","hits","orderedDigest"]:
            assert a[field]==baseline[field],(key,field)
        assert sum(int(a[k]) for k in ["queries","tagChanges","moves","adds","removes"])==256
        assert int(a["within"])+int(a["crossSection"])==int(a["moves"])
        assert int(a["adds"])==int(a["removes"])
        if key[1].endswith(("H","J")) and key[3]!="noQuery":
            assert int(a["indexSections"])+int(a["fallbackSections"])>0,key
        if key[1].endswith("A") and key[1].startswith("S"): assert int(a["fallbackSections"])==0
        metric=row["primaryMetric"]
        base=observed[(s,"N",key[2],key[3])]["primaryMetric"]["score"]
        alloc=row["secondaryMetrics"].get("gc.alloc.rate.norm",{}).get("score")
        rows.append(dict(zip(["scenario","structure","geometry","workload"],key),ns_per_op=metric["score"],score_error=metric.get("scoreError"),speedup=base/metric["score"],bytes_per_op=alloc))
        audit_rows.append(a)
# Positive and negative witnesses: all hybrids index dense tiny and fall back on sparse sections.
# Dense S4J may legitimately use every one of the 64 cells (cap 128).
for structure in ["S4H","S2H","S1H","S4J","S2J","S1J"]:
    tiny=next(a for a in audit_rows if (a["scenario"],a["structure"],a["geometry"],a["workload"])==("d4096",structure,"tiny","queryHeavy"))
    mixed=next(a for a in audit_rows if (a["scenario"],a["structure"],a["geometry"],a["workload"])==("d4096",structure,"mixed","queryHeavy"))
    sparse=next(a for a in audit_rows if (a["scenario"],a["structure"],a["geometry"],a["workload"])==("d16",structure,"mixed","queryHeavy"))
    assert int(tiny["indexSections"])>0,structure
    assert int(sparse["fallbackSections"])>0 and int(sparse["indexSections"])==0,structure
    if structure=="S4J":
        assert int(mixed["fallbackSections"])==0 and int(mixed["indexSections"])>0,structure
    else:
        assert int(mixed["fallbackSections"])>0,structure
out=pathlib.Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True)
for name,records in [("timing.csv",rows),("audit.csv",audit_rows)]:
    with (out/name).open("w") as f:
        writer=csv.DictWriter(f,fieldnames=list(records[0]));writer.writeheader();writer.writerows(records)
(out/"summary.json").write_text(json.dumps({"status":"passed","jar_sha256":digest,"conditions":len(rows),"forks":3*len(rows),"scenarios":len(expected),"timing":rows},indent=2))
print(f"verified {len(rows)} conditions, {3*len(rows)} forks, {len(expected)} scenarios")
