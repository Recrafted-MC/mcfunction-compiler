#!/usr/bin/env python3
"""Verify original archived summaries and evaluate fixed policy family."""
import hashlib,json,re,sys,zipfile
from pathlib import Path
from ir078_spatial_policy import POLICIES,evaluate
PINS={
 "A":(16343364142,"ir078c0b7a-summary","3199373274420e0012b6359396d126d9870eca69f031d5fac8dc7b9dd4484e54",36),
 "A1":(16353442652,"ir078c0b7a1-summary","0ddc9368cba1e18c7059c94468d83f60ae469c5e4fa432e69d5eb075190287db",84),
 "A2":(16354823709,"ir078c0b7a2-summary","fd369f03edb0fa84c3b4b0d08eb34ebb445b2f97f5cbf544db16071f3c241108",186),
}
SHAPES={"near_all":(3,False),"near_one":(3,True),"mid_nearest":(25,False),"mid_random":(25,False),"wide_random":(60,False),"wide_all":(60,False),"mid_one":(25,True),"wide_one":(60,True)}
OLD={"small":16,"medium":128,"large":1024,"dense":128,"spread":128,"local16":128,"control1":1,"control128":128}
def load(root):
    rows=[]
    for study,(aid,name,digest,count) in PINS.items():
        p=Path(root)/f"{aid}-{name}.zip"
        assert hashlib.sha256(p.read_bytes()).hexdigest()==digest,p
        with zipfile.ZipFile(p) as z:
            assert z.testzip() is None
            files=[n for n in z.namelist() if n.endswith("/summary.json")]
            assert len(files)==1
            data=json.loads(z.read(files[0]))
        assert data["complete"] and len(data["cases"])==count
        assert len({(c["layout"],c["shape"]) for c in data["cases"]})==count
        for c in data["cases"]:
            n=OLD.get(c["layout"])
            if n is None:n=int(re.match(r"[rbe](\d+)",c["layout"])[1])
            extent,early=SHAPES[c["shape"]]
            assert len(c["timing"])==2
            rows.append({**c,"study":study,"n":n,"extent":extent,"early":early})
    return rows
def main(root,out):
    cases=load(root);result={"scope":"retrospective, in-sample, equal query weights, no decision overhead","pins":PINS,"cells":len(cases),"policies":{}}
    for name in POLICIES:
        result["policies"][name]={"qualified_quality":evaluate(cases,name),"all_descriptive":evaluate(cases,name,False),"by_study":{s:{"quality":evaluate([c for c in cases if c["study"]==s],name),"all":evaluate([c for c in cases if c["study"]==s],name,False)} for s in PINS}}
    out=Path(out);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2)+"\n")
    print("IR078C0B7B1",json.dumps(result),flush=True)
if __name__=="__main__":main(sys.argv[1],sys.argv[2])
