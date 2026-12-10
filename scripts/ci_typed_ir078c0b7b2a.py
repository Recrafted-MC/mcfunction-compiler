#!/usr/bin/env python3
"""Small runtime boundary oracle, before any corrected holdout timing."""
import json,os,sys,time
from pathlib import Path
import ci_typed_ir078c0b7b2 as m
import ci_typed_ir078c0 as pilot
import ci_typed_ir078c0b3 as readiness
import ci_typed_ir061_compositional as fixture
from ci_typed_ir077_measurement import flags
from ci_typed_ir013 import stop

OUT=pilot.ROOT/"build/reports/COMPILER-IR-078C0B7B2A-PREFLIGHT"
REPRESENTATIVE=("s24_sparse","m6_large_other","m6_absent")
def boundary_points(extents):
    # For each axis, test just outside, on, and just inside both faces.
    # Binary fractions make the boundary coordinates exact.
    o=m.ORIGIN
    center=tuple(v+(d+1)/2 for v,d in zip(o,extents))
    rows=[("center",center,True)]
    for axis,label in enumerate("xyz"):
        lo=o[axis];hi=lo+extents[axis]+1
        for name,value,expected in (
            ("lo_out",lo-.25,False),("lo_face",lo,False),("lo_in",lo+.25,True),
            ("hi_in",hi-.25,True),("hi_face",hi,False),("hi_out",hi+.25,False)):
            p=list(center);p[axis]=value
            rows.append((label+"_"+name,tuple(p),expected))
    return rows
def write(p,v):m.write(p,v)
def switch(c,stack,route):
    if stack=="lb113":return m.switch(c,route)
    assert route=="native"
    return None
def geometry(c,stack,dest,report):
    # Both boxes may reach beyond origin chunk. Add negative neighbor chunks
    # to ensure outside-face witnesses are also available natively.
    c.command("forceload add -16 -16 112 48")
    chunks=[(x,z) for x in range(-16,113,16) for z in range(-16,49,16)]
    deadline=time.monotonic()+60
    while True:
        n=0
        for x,z in chunks:
            c.command(f"execute store success score #loaded fc_ir run execute if loaded {x} 65 {z}")
            n+=m.score(c,"#loaded")
        if n==len(chunks):break
        assert time.monotonic()<deadline,"boundary chunks not loaded"
        time.sleep(.1)
    for x,z in chunks:
        c.command(f"execute store success score #forced fc_ir run forceload query {x} {z}")
        assert m.score(c,"#forced")==1,(x,z)
    report["loaded_forced_chunks"]=len(chunks)
    for shape,extents in m.BOXES.items():
        switch(c,stack,"native")
        c.command("tick unfreeze");c.command("kill @e[tag=fc7_boundary]")
        points=boundary_points(extents)
        for name,point,wanted in points:
            x,y,z=point;tags=["fc7_boundary","fc7_boundary_"+name]
            c.command(f"summon minecraft:marker {x:.2f} {y:.2f} {z:.2f} "+json.dumps({"Tags":tags},separators=(",",":")))
        streak=[];samples=[];start=readiness.tick(c);deadline=time.monotonic()+60
        for _ in range(100):
            row={"count":m.read_count(c,"@e[type=minecraft:marker,tag=fc7_boundary]"),
                 "loaded":m.loaded(c),"end_tick":readiness.tick(c)}
            row["ready"]=row["count"]==len(points) and row["loaded"]==len(m.CHUNKS)
            streak=readiness.next_streak(streak,row);samples.append(row)
            if readiness.stable(streak):break
            assert row["end_tick"]-start<200 and time.monotonic()<deadline,"boundary visibility timeout"
            time.sleep(.1)
        assert readiness.stable(streak),samples
        c.command("tick freeze");tick=readiness.tick(c);time.sleep(.15)
        assert readiness.tick(c)==tick
        group={"shape":shape,"extents":extents,"readiness":samples,"cases":[]}
        report["geometry"].append(group)
        spatial=",".join(f"d{k}={v}" for k,v in zip("xyz",extents))
        for route in (("native","indexed") if stack=="lb113" else ("native",)):
            switch(c,stack,route)
            for name,point,wanted in points:
                tag="fc7_boundary_"+name
                base=f"@e[type=minecraft:marker,tag={tag}"
                global_count=m.read_count(c,base+"]")
                # Retain exact reported position to distinguish geometry
                # semantics from summon coordinate normalization.
                pos=c.command("data get entity "+base+",limit=1] Pos")
                observed=m.read_count(c,base+","+spatial+"]")
                absent_sel=base+","+spatial+"]"
                m.setscore(c,"#absent",0)
                c.command(f"execute positioned 0.5 65 0.5 unless entity {absent_sel} run scoreboard players set #absent fc_ir 1")
                row={"route":route,"name":name,"point":point,"expected":int(wanted),"observed":observed,
                     "global_count":global_count,"reported_pos":pos,"absence":m.score(c,"#absent")}
                group["cases"].append(row);write(dest/"boundary.json",report)
                assert global_count==1 and observed==int(wanted) and row["absence"]==int(not wanted),(shape,row)
            assert m.read_count(c,f"@e[type=minecraft:marker,tag=fc7_boundary,{spatial}]")==sum(w for _,_,w in points)
        assert readiness.tick(c)==tick
    switch(c,stack,"native")
    c.command("tick unfreeze");c.command("kill @e[tag=fc7_boundary]")

def run(stack):
    assert stack in ("lithium","lb113")
    dest=OUT/stack;dest.mkdir(parents=True,exist_ok=True)
    os.environ.update(FC_IR078C0A_FIXTURE_STACK=stack,FC_IR078C0_STACK=stack,FC_IR078C0_SELECTOR="true",FC_IR078C0_NBT="true",FC_IR078C0B3_FORCELOAD_FIX="true")
    base=fixture.base;base.OUT=dest
    functions={"fc7_loaded":m.functions("census",0)["fc7_loaded"],"fc7_order":m.functions("census",0)["fc7_order"]}
    for layout in REPRESENTATIVE:functions["fc7_setup_"+layout]=m.setup_commands(layout)
    base.FUNCTIONS=functions;base.options=lambda _:flags("native","fc_ir")
    p=c=l=None;report={"stack":stack,"status":"started","geometry":[],"representative":{}}
    try:
        p,c,l=base.start("native");report["stack_status"]=pilot.verify_stack(c,stack,dest)
        c.command("gamerule doMobSpawning false")
        geometry(c,stack,dest,report)
        if stack=="lb113":
            for layout in REPRESENTATIVE:
                tick=m.gate(c,layout,dest);rows={};report["representative"][layout]=rows
                for shape in m.shapes_for(layout):
                    witness={};rows[shape]={"last_witness":witness}
                    rows[shape]["result"]=m.preflight(c,layout,shape,witness=witness)
                    write(dest/"boundary.json",report)
                assert readiness.tick(c)==tick
                c.command("tick unfreeze")
        report["status"]="complete"
    except Exception as exc:
        report["error"]=repr(exc);raise
    finally:
        try:
            if p is not None:stop(p,c,l);pilot.verify_loaded(dest,stack)
        finally:write(dest/"boundary.json",report)
    print("IR078C0B7B2A_BOUNDARY",json.dumps({"stack":stack,"status":report["status"],"geometry_cases":sum(len(g["cases"]) for g in report["geometry"]),"representative_cases":sum(len(g) for g in report["representative"].values())}),flush=True)
if __name__=="__main__":
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    pilot.acquire();run(sys.argv[1])
