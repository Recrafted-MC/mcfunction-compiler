#!/usr/bin/env python3
"""IR073 native data/nbt state, ordered provider access and queue parity."""
import json
import os
import sys
import ci_typed_ir061_compositional as prior
import ci_typed_ir063_reentrant as reentrant
import ci_typed_ir072_scores as previous
from ci_typed_ir065_coverage import parse,Boundary
from ci_typed_ir013 import stat

base=prior.base
OUT=base.ROOT/"build/reports/COMPILER-IR-073"
ARMS=previous.ARMS
KEYS=("lowered","entered","fallbacks","queued","skipped","leaf","success","errors","set","insert","remove","merge","get","from","value","targets","sources","writes","changes","queries","no_change")
STORE=previous.STORE
AFTER=previous.AFTER
S="storage fc_ir:ir073"
E="@e[tag=fc061_1,limit=1]"
B="block 10 64 1"
M="data modify "+S+" "
G="data get "+S+" "
R="data remove "+S+" "
ROOTS={
 "set":[STORE+M+"x set value 7"],
 "unchanged":[STORE+M+"x set value 1",AFTER],
 "copy":[STORE+M+"copy set from "+S+" obj",M+"obj.a set value 9"],
 "last":[STORE+M+"x set from "+S+" nums[]"],
 "whole":[STORE+M+"copy set from storage fc_ir:ir073_src"],
 "append":[STORE+M+"nums append value 4"],
 "prepend":[STORE+M+"nums prepend value 0"],
 "insert":[STORE+M+"nums insert 1 value 9"],
 "insert_bad":[STORE+M+"nums insert 99 value 9",AFTER],
 "append_self":[STORE+M+"nums append from "+S+" nums[]"],
 "append_from":[STORE+M+"nums append from storage fc_ir:ir073_src nums[]"],
 "remove":[STORE+R+"nums[0]"],
 "remove_many":[STORE+R+"rows[].a"],
 "remove_missing":[STORE+R+"absent",AFTER],
 "set_many":[STORE+M+"rows[].a set value 8"],
 "merge_root":[STORE+"data merge "+S+" {obj:{b:4},x:8}"],
 "merge_path":[STORE+M+"obj merge value {a:5,b:6}"],
 "merge_many":[STORE+M+"rows[] merge value {a:9,b:1}"],
 "merge_from":[STORE+M+"obj merge from "+S+" rows[]"],
 "merge_bad":[STORE+M+"obj merge value 7",AFTER],
 "merge_unchanged":[STORE+M+"obj merge value {a:1}",AFTER],
 "get_number":[STORE+G+"negative"],
 "get_scaled":[STORE+G+"negative 2"],
 "get_list":[STORE+G+"nums"],
 "get_string":[STORE+G+"word"],
 "get_root":[STORE+"data get "+S],
 "get_multiple":[STORE+G+"nums[]",AFTER],
 "get_missing":[STORE+G+"absent",AFTER],
 "get_not_number":[STORE+G+"word 2",AFTER],
 "source_missing":[STORE+M+"x set from "+S+" absent",AFTER],
 "source_first":[STORE+"data modify entity @e[tag=fc073_absent,limit=1] data.x set from "+S+" absent",AFTER],
 "target_missing":[STORE+"data modify entity @e[tag=fc073_absent,limit=1] data.x set from "+S+" x",AFTER],
 "entity_write":[STORE+f"data modify entity {E} data.x set from "+S+" x"],
 "entity_read":[STORE+M+f"copy set from entity {E} data"],
 "entity_merge":[STORE+f"data merge entity {E} {{data:{{y:5}}}}"],
 "block_write":[STORE+f"data modify {B} Items[0].count set value 5"],
 "block_read":[STORE+M+f"copy set from {B} Items"],
 "block_missing":[STORE+"data modify block 1 64 1 Items set value []",AFTER],
 "literal_twice":["function fc_ir:ir073_literal_child",M+"copy.a set value 9","function fc_ir:ir073_literal_child"],
 "literal_fanout":[f"execute positioned 0 64 0 as {previous.ACTIVE} run data modify entity @s data set value {{x:7}}",f"data modify entity {E} data.x set value 9"],
 "fanout":[f"execute positioned 0 64 0 as {previous.ACTIVE} store result score @s fc_out run data modify entity @s data.x set value 9",AFTER],
 "guard":["execute if score #gate fc_ir matches 1 run "+M+"x set value 7",AFTER],
 "nested":["execute if score #gate fc_ir matches 1 run execute positioned 0 64 0 run "+M+"x set value 7"],
 "summon":["execute positioned 1 64 1 summon minecraft:marker run data modify entity @s data.x set value 7"],
 "macro":["$"+M+"x set from "+S+" nums[$(index)]"],
 "census":[M+"x set value 7","scoreboard players set #calls fc_ir 1"],
 "string_native":[STORE+M+"word set string "+S+" word 1 3"],
 "return_suffix":["return run "+M+"x set value 7",AFTER],
 "unknown_prefix":["execute if function fc_ir:ir073_yes run "+M+"x set value 7",AFTER],
}
EXCLUDED={"string_native","return_suffix","unknown_prefix"}
CHILDREN={"ir073_yes":["return 1"],"ir073_literal_child":[M+"copy set value {a:3}"]}
INIT='{x:1,negative:-1.25d,word:"abcd",nums:[1,2,3],obj:{a:1},rows:[{a:1},{a:2}]}'
def active(arm):return arm in ("interpreter","bytecode")
def options(arm):
    return previous.options(arm)|{"FC_TYPED_IR_GENERAL_SCORE":str(arm!="native").lower(),
        "FC_TYPED_IR_DATA_TERMINALS":str(active(arm)).lower()}
def metrics(c):
    raw=c.command("functioncompiler ir008")
    return {k:stat(raw,"ir073_"+k) for k in KEYS}
def delta(a,b):return {k:b[k]-a[k] for k in a}
def setup(c):
    prior.establish(c)
    c.command("setblock 10 64 1 minecraft:chest")
    assert "chest" in c.command("data get block 10 64 1")
def reset(c,name,n=3,gate=1):
    prior.reset(c,n,gate)
    c.command("kill @e[type=minecraft:marker,tag=!fc061_marker]")
    for k in ("x","negative","word","nums","obj","rows","copy"):
        c.command(R+k)
    c.command("data merge "+S+" "+INIT)
    c.command("data merge storage fc_ir:ir073_src {x:99,nums:[8,9]}")
    for i in range(1,4):
        c.command(f"data modify entity @e[tag=fc061_{i},limit=1] data set value {{x:{i+10}}}")
    c.command(f'data modify {B} Items set value [{{Slot:0b,id:"minecraft:stone",count:2}}]')
def read(c,command):
    # The native data response contains the target's name followed by the
    # SNBT value. No UUID or unstable root entity metadata is compared.
    reply=c.command(command)
    if " has the following " in reply and ": " in reply:
        return reply.split(": ",1)[1].strip()
    if "Found no elements matching" in reply:return None
    return reply.strip()
def data_snapshot(c):
    r={k:read(c,G+k) for k in ("x","negative","word","nums","obj.a","obj.b","rows[0].a","rows[1].a","rows[0].b","rows[1].b","copy","copy.a","copy.x")}
    for i in range(1,4):
        r[f"entity{i}"]=read(c,f"data get entity @e[tag=fc061_{i},limit=1] data.x")
    r["entity_y"]=read(c,f"data get entity {E} data.y")
    r["block_count"]=read(c,f"data get {B} Items[0].count")
    c.command("execute store result score #probe fc_ir run execute if entity @e[type=minecraft:marker,tag=!fc061_marker,nbt={data:{x:7}}]")
    r["summoned"]=prior.score(c,"#probe")
    return r
def snap(c):return prior.snapshot(c)|data_snapshot(c)
def invoke(c,name,callback=False):
    target="function fc_ir:ir073_"+name+(" {index:1}" if name=="macro" else "")
    if callback:target=STORE+target
    return c.command(target)
def conservation(m):
    assert m["leaf"]==sum(m[k] for k in ("set","insert","remove","merge","get")),m
    assert m["leaf"]==m["success"]+m["errors"] and m["queued"]>=m["leaf"],m
    assert m["writes"]+m["queries"]==m["success"] and m["changes"]>=m["writes"],m
    assert m["targets"]<=m["leaf"] and m["sources"]==m["from"] and m["no_change"]<=m["errors"],m
def run(arm):
    base.options=lambda _:options(arm)
    p,c,l=base.start("native")
    r={"arm":arm,"cases":{},"witnesses":{},"layouts":{},"status":"started"}
    try:
        assert "fixture_build=false" in c.command("functioncompiler status")
        setup(c)
        for name in ROOTS:
            reset(c,name)
            before=metrics(c) if arm!="native" else None
            invoke(c,name)
            state=snap(c);r["cases"][name+"/full"]=state
            expected={
                "set":{"x":"7","#result":1,"#success":1},
                "unchanged":{"x":"1","#result":0,"#success":0,"#after":1},
                "copy":{"copy.a":"1","obj.a":"9"},
                "last":{"x":"3","#result":1},
                "append":{"nums":"[1, 2, 3, 4]"},
                "prepend":{"nums":"[0, 1, 2, 3]"},
                "insert":{"nums":"[1, 9, 2, 3]"},
                "insert_bad":{"nums":"[1, 2, 3]","#success":0,"#after":1},
                "append_self":{"nums":"[1, 2, 3, 1, 2, 3]"},
                "append_from":{"nums":"[1, 2, 3, 8, 9]"},
                "remove":{"nums":"[2, 3]","#result":1},
                "remove_many":{"rows[0].a":None,"rows[1].a":None,"#result":2},
                "remove_missing":{"#result":0,"#success":0,"#after":1},
                "set_many":{"rows[0].a":"8","rows[1].a":"8","#result":2},
                "merge_root":{"x":"8","obj.a":"1","obj.b":"4"},
                "merge_path":{"obj.a":"5","obj.b":"6"},
                "merge_many":{"rows[0].a":"9","rows[1].a":"9","#result":2},
                "merge_from":{"obj.a":"2"},
                "merge_bad":{"obj.a":"1","#success":0,"#after":1},
                "merge_unchanged":{"#success":0,"#after":1},
                "get_number":{"#result":-2,"#success":1},
                "get_scaled":{"#result":-3,"#success":1},
                "get_list":{"#result":3,"#success":1},
                "get_string":{"#result":4,"#success":1},
                "get_multiple":{"#success":0,"#after":1},
                "get_missing":{"#success":0,"#after":1},
                "get_not_number":{"#success":0,"#after":1},
                "source_missing":{"x":"1","#success":0,"#after":1},
                "source_first":{"#success":0,"#after":1},
                "target_missing":{"#success":0,"#after":1},
                "entity_write":{"entity1":"1","#success":1},
                "entity_read":{"copy.x":"11","#success":1},
                "entity_merge":{"entity_y":"5"},
                "block_write":{"block_count":"5","#success":1},
                "block_missing":{"#success":0,"#after":1},
                "literal_twice":{"copy.a":"3"},
                "literal_fanout":{"entity1":"9","entity2":"7","entity3":"7"},
                "fanout":{"entity1":"9","entity2":"9","entity3":"9"},
                "guard":{"x":"7"},"nested":{"x":"7"},"summon":{"summoned":1},
                "macro":{"x":"2"},"census":{"x":"7","#calls":1},
                "return_suffix":{"x":"7","#after":0},"unknown_prefix":{"x":"7","#after":1},
            }
            if name in expected:assert all(state[k]==v for k,v in expected[name].items()),(name,state,expected[name])
            if arm!="native":
                m=delta(before,metrics(c));r["witnesses"][name]=m
                layout_name="literal_child" if name=="literal_twice" else name
                layout=c.command(f"functioncompiler coverage fc_ir:ir073_{layout_name} 0");r["layouts"][name]=layout
                if active(arm) and name not in EXCLUDED:
                    assert "outcome=COMPOSITIONAL_PLAN" in layout and "data_terminal=-" not in layout,(name,layout)
                    assert m["entered"]>0 and m["leaf"]>0,(name,m)
                    conservation(m)
                    if name=="literal_twice":assert m["writes"]==m["value"]==3,m
                    if name=="literal_fanout":assert m["writes"]==m["value"]==4,m
                    if name=="source_first":assert m["sources"]==1 and m["targets"]==0 and m["errors"]==1,m
                    if name=="target_missing":assert m["sources"]==m["targets"]==m["errors"]==1,m
                    if name in ("unchanged","remove_missing","merge_unchanged"):assert m["writes"]==0 and m["errors"]==1,m
                else:
                    assert "data_terminal=-" in layout,(name,layout)
                    assert not any(m.values()),(name,m)
        scenarios=[(name,3,1,q,65536,False) for name in
            ("copy","append_self","merge_many","remove_many","source_first","entity_write","block_write","fanout","guard","nested")
            for q in (1,2,3,4,5,6,8,12,32,65536)]
        scenarios += [(name,n,g,65536,65536,False) for name in ("guard","fanout","nested") for n,g in ((0,1),(1,1),(3,0))]
        scenarios += [(name,3,1,65536,limit,False) for name in ("fanout","guard","nested") for limit in (1,2,3,4)]
        scenarios += [(name,3,1,q,65536,True) for name in ("set","copy","get_scaled","source_first") for q in (4,12,65536)]
        for name,n,g,q,fork_limit,callback in scenarios:
            reset(c,name,n,g)
            c.command(f"gamerule minecraft:max_command_sequence_length {q}")
            c.command(f"gamerule minecraft:max_command_forks {fork_limit}")
            invoke(c,name,callback)
            c.command("gamerule minecraft:max_command_sequence_length 65536")
            c.command("gamerule minecraft:max_command_forks 65536")
            r["cases"][f"{name}/{n}/{g}/{q}/{fork_limit}/{callback}"]=snap(c)
        reset(c,"set")
        before=metrics(c) if arm!="native" else None
        assert "trace" in c.command("debug function fc_ir:ir073_set").lower()
        r["cases"]["trace"]=snap(c)
        if active(arm):
            m=delta(before,metrics(c));assert m["fallbacks"]==1 and m["leaf"]==0,m
        reset(c,"census")
        b=Boundary(c,arm);assert "FC_EXEC started" in b.command("functioncompiler exec-census-start")
        invoke(c,"census")
        assert "overflow=0" in b.command("functioncompiler exec-census-stop")
        assert prior.score(c,"#calls")==1 and read(c,G+"x")=="7"
        if arm!="native":
            m=metrics(c);r["metrics"]=m;conservation(m)
            if active(arm):
                for k in KEYS:assert m[k]>0,(k,m)
            else:assert not any(m.values()),m
            assert stat(c.command("functioncompiler ir008"),"direct_function_executed")==0
        r["status"]="accepted"
    except BaseException as e:
        r.update(status="invalid",error=repr(e));raise
    finally:
        base.stop(p,c,l)
        dest=OUT/(arm+".server.log" if arm!="native" else "reference-native.server.log")
        (OUT/"native.server.log").replace(dest)
        (OUT/(arm+".json")).write_text(json.dumps(r,indent=2)+"\n")
    census=parse(dest.read_text(errors="replace"),"fc_ir");d=census["summary"]["dynamic"]
    assert d["visits"]==2 and d["native_ambiguous"]==0,(arm,d)
    if active(arm):
        assert d["boundary"]==2 and d["native"]==0 and census["runtime_deltas"]["ir073_writes"]==1,(d,census["runtime_deltas"])
    elif arm=="control":assert d["boundary"]==1 and d["native"]==1,d
    else:assert d["native"]==2,d
    r["census_witness"]=d
    print("IR073_ARM "+json.dumps({"arm":arm,"cases":len(r["cases"]),"metrics":r.get("metrics"),"census":d}),flush=True)
    return r
def listener_run(arm):
    roots={
      "ir073_trigger":[M+"x set value 7","scoreboard players set #ir013_trigger fc_ir 1",M+"copy set from "+S+" obj"],
      "ir073_cascade":[M+"x set value 7","scoreboard players set #ir014_chain fc_ir 1",M+"copy set from "+S+" nums"],
      "ir073_drop":[M+"x set value 7","scoreboard players set #ir014_drop fc_ir 1",M+"copy set from "+S+" obj"],
      "ir073_recreate":[M+"x set value 7","scoreboard players set #ir014_recreate fc_ir 1",M+"copy set from "+S+" obj"],
    }
    children={k:v.copy() for k,v in reentrant.CHILDREN.items()}
    children["ir013_injected"].append(M+"obj.a set value 17")
    children["ir014_inject_second"].append(M+"nums append value 9")
    children["ir014_inject_drop"].append(M+"obj.a set value 21")
    children["ir014_inject_recreate"].append(M+"obj.a set value 19")
    base.FUNCTIONS=roots|children
    base.options=lambda _:options(arm)|{"FC_TYPED_IR_REENTRANT_TEST_OBSERVER":"true","FC_IR065_CENSUS":"false"}
    p,c,l=base.start("native");r={"arm":arm,"cases":{}}
    try:
        assert "fixture_build=true" in c.command("functioncompiler status")
        setup(c)
        for name in roots:
            for q in (1,2,3,4,5,6,8,12,16,32,65536):
                reentrant.reset(c);reset(c,name)
                before=stat(c.command("fc_ir013_status"),"reentrant_test_injections")
                c.command(f"gamerule minecraft:max_command_sequence_length {q}")
                c.command("function fc_ir:"+name)
                c.command("gamerule minecraft:max_command_sequence_length 65536")
                state=reentrant.snapshot(c)|data_snapshot(c)
                state["injections"]=stat(c.command("fc_ir013_status"),"reentrant_test_injections")-before
                r["cases"][f"{name}/{q}"]=state
                if q==65536:
                    assert state["injections"]>0,(name,state)
                    if name=="ir073_cascade":assert state["nums"]=="[1, 2, 3, 9]",state
                    else:assert state["copy.a"]=={"ir073_trigger":"17","ir073_drop":"21","ir073_recreate":"19"}[name],(name,state)
        if arm!="native":
            r["metrics"]=metrics(c);conservation(r["metrics"])
            if active(arm):assert r["metrics"]["writes"]>0 and r["metrics"]["from"]>0,r
            else:assert not any(r["metrics"].values()),r
        print("IR073_REENTRANT "+json.dumps({"arm":arm,"cases":len(r["cases"]),"metrics":r.get("metrics")}),flush=True)
        return r
    finally:
        base.stop(p,c,l)
        (OUT/"native.server.log").replace(OUT/(arm+".server.log" if arm!="native" else "reference-native.server.log"))
        (OUT/(arm+".json")).write_text(json.dumps(r,indent=2)+"\n")
def main():
    global OUT
    listener=len(sys.argv)>1 and sys.argv[1]=="reentrant"
    if listener:OUT=OUT.with_name(OUT.name+"-REENTRANT")
    OUT.mkdir(parents=True,exist_ok=True);base.OUT=OUT
    roots={"ir073_"+k:v for k,v in ROOTS.items()}
    assert not roots.keys() & CHILDREN.keys()
    base.FUNCTIONS=roots|CHILDREN
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    result={"status":"started","arms":[],"performance_claim":False}
    try:
        for arm in ARMS:
            row=(listener_run if listener else run)(arm);result["arms"].append(row)
            ref=result["arms"][0]["cases"]
            assert row["cases"]==ref,(arm,[(k,v,row["cases"].get(k)) for k,v in ref.items() if row["cases"].get(k)!=v][:8])
        result["status"]="accepted"
    except BaseException as e:
        result.update(status="invalid",error=repr(e));raise
    finally:(OUT/"results.json").write_text(json.dumps(result,indent=2)+"\n")
if __name__=="__main__":main()
