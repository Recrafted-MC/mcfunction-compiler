#!/usr/bin/env python3
"""IR069 native differential: function tags, live native argument providers, frames."""
import json
import os
import sys
import ci_typed_ir061_compositional as prior
import ci_typed_ir063_reentrant as reentrant
from ci_typed_ir065_coverage import flags, parse, Boundary
from ci_typed_ir013 import stat

base=prior.base
OUT=base.ROOT/"build/reports/COMPILER-IR-069"
ARMS=("native","control","interpreter","bytecode")
KEYS=("lowered","entered","fallbacks","invoked","skipped","tag","none","inline","storage","entity","block","path","whole")
SEL=prior.SEL
M="fc_ir:ir069_macro"
TAG="#fc_ir:ir069_order"
AFTER="scoreboard players add #after fc_ir 1"
DEAD="scoreboard players add #dead fc_ir 100"
ROOTS={
    "tag":[f"function {TAG}"],
    "tag_empty":["function #fc_ir:ir069_empty"],
    "tag_missing":["function #fc_ir:ir069_missing",AFTER],
    "missing":["function fc_ir:ir069_nonexistent {value:3}",AFTER],
    "inline":[f"function {M} {{value:3}}"],
    "storage_whole":[f"function {M} with storage fc_ir:args"],
    "storage_path":[f"function {M} with storage fc_ir:args nested"],
    "storage_missing":[f"function {M} with storage fc_ir:missing absent",AFTER],
    "storage_noncompound":[f"function {M} with storage fc_ir:args value",AFTER],
    "storage_multiple":[f"function {M} with storage fc_ir:args items[]",AFTER],
    "bad_macro":[f"function {M} {{wrong:3}}",AFTER],
    "bad_expansion":[f'function {M} {{value:"not_a_score"}}',AFTER],
    "entity_whole":["function fc_ir:ir069_entity_macro with entity @e[tag=fc061_1,limit=1]"],
    "entity_path":[f"function {M} with entity @e[tag=fc061_2,limit=1] data"],
    "entity_missing":[f"function {M} with entity @e[tag=fc069_absent,limit=1] data",AFTER],
    "block_whole":["function fc_ir:ir069_block_macro with block 9 64 1"],
    "block_path":["function fc_ir:ir069_count_macro with block 9 64 1 Items[0]"],
    "block_missing":[f"function {M} with block 1 64 1",AFTER],
    "guard":[f"execute if score #gate fc_ir matches 1 if score #gate fc_ir matches 1.. run function {M} with storage fc_ir:args nested",AFTER],
    "fanout":[f"execute positioned 0 64 0 as {SEL} at @s run function {M} with entity @s data",AFTER],
    "tag_fanout":[f"execute positioned 0 64 0 as {SEL} run function {TAG}",AFTER],
    "tag_inline":["function #fc_ir:ir069_macro_tag {value:3}"],
    "tag_storage":["function #fc_ir:ir069_macro_tag with storage fc_ir:args nested"],
    "store":[f"execute store result score #result fc_ir run function {M} {{value:3}}",AFTER],
    "store_fanout":[f"execute positioned 0 64 0 as {SEL} store result score @s fc_out run function {M} with entity @s data",AFTER],
    "store_tag":[f"execute store result score #result fc_ir run function {TAG}",AFTER],
    "live_storage":[f"function {M} with storage fc_ir:args nested","data modify storage fc_ir:args nested.value set value 7",f"function {M} with storage fc_ir:args nested"],
    "live_entity":[f"function {M} with entity @e[tag=fc061_1,limit=1] data","data modify entity @e[tag=fc061_1,limit=1] data.value set value 8",f"function {M} with entity @e[tag=fc061_1,limit=1] data"],
    "live_block":["function fc_ir:ir069_count_macro with block 9 64 1 Items[0]","item replace block 9 64 1 container.0 with minecraft:stone 2","function fc_ir:ir069_count_macro with block 9 64 1 Items[0]"],
    "expanded":[f"$function {M} {{value:$(value)}}"],
    "return_nested":[f"return run function {M} {{value:3}}",DEAD],
    "unknown_prefix":[f"execute if function fc_ir:ir069_yes run function {M} {{value:3}}",AFTER],
    "reload_tag":[f"function {TAG}"],
    "census":[f"function #fc_ir:ir069_witness"],
}
CHILDREN={
    "ir069_macro":["scoreboard players operation #order fc_ir *= #ten fc_ir","$scoreboard players add #order fc_ir $(value)","scoreboard players add #calls fc_ir 1","$return $(value)",DEAD],
    "ir069_entity_macro":[f"$function {M} $(data)"],
    "ir069_block_macro":["$scoreboard players add #order fc_ir $(x)"],
    "ir069_count_macro":["scoreboard players operation #order fc_ir *= #ten fc_ir","$scoreboard players add #order fc_ir $(count)"],
    "ir069_a":["scoreboard players operation #order fc_ir *= #ten fc_ir","scoreboard players add #order fc_ir 1","return 1",DEAD],
    "ir069_b":["scoreboard players operation #order fc_ir *= #ten fc_ir","scoreboard players add #order fc_ir 2","return 2",DEAD],
    "ir069_yes":["return 1"],
    "ir069_w1":["scoreboard players set #order fc_ir 1"],
    "ir069_w2":["scoreboard players add #order fc_ir 2"],
    "ir069_load":["scoreboard objectives add fc069_reload dummy","scoreboard players set #loaded fc069_reload 1"],
}
TAGS={"ir069_order":["fc_ir:ir069_a","fc_ir:ir069_b"],"ir069_empty":[],
      "ir069_macro_tag":["fc_ir:ir069_macro","fc_ir:ir069_macro_second"],
      "ir069_witness":["fc_ir:ir069_w1","fc_ir:ir069_w2"]}
CHILDREN["ir069_macro_second"]=["scoreboard players operation #order fc_ir *= #ten fc_ir","$scoreboard players add #order fc_ir $(value)","scoreboard players add #calls fc_ir 1","$return $(value)"]
EXPECTED={"tag":12,"inline":3,"storage_whole":9,"storage_path":5,"entity_whole":1,"entity_path":2,
          "block_whole":9,"block_path":6,"guard":5,"fanout":123,"tag_fanout":121212,
          "tag_inline":33,"tag_storage":55,"store":3,"store_fanout":123,"store_tag":12,
          "live_storage":57,"live_entity":18,"live_block":62,"expanded":4,"return_nested":3,"reload_tag":12,"census":3}
LABELS={"tag":"TAG_NONE","tag_empty":"TAG_NONE","tag_missing":"TAG_NONE","missing":"ID_INLINE",
        "inline":"ID_INLINE","storage_whole":"ID_STORAGE","storage_path":"ID_STORAGE_PATH",
        "entity_whole":"ID_ENTITY","entity_path":"ID_ENTITY_PATH","block_whole":"ID_BLOCK","block_path":"ID_BLOCK_PATH",
        "guard":"ID_STORAGE_PATH","fanout":"ID_ENTITY_PATH","tag_fanout":"TAG_NONE","tag_inline":"TAG_INLINE",
        "tag_storage":"TAG_STORAGE_PATH","store":"ID_INLINE","store_fanout":"ID_ENTITY_PATH","store_tag":"TAG_NONE",
        "expanded":"ID_INLINE","unknown_prefix":"-","return_nested":"-","census":"TAG_NONE"}
original_fixture=base.fixture
def fixture(work):
    original_fixture(work)
    root=work/"world/datapacks"/base.PACK/"data"
    tags=root/"fc_ir/tags/function";tags.mkdir(parents=True,exist_ok=True)
    for name,values in TAGS.items():(tags/(name+".json")).write_text(json.dumps({"values":values}))
    load=root/"minecraft/tags/function";load.mkdir(parents=True,exist_ok=True)
    (load/"load.json").write_text(json.dumps({"values":["fc_ir:ir069_load"]}))
base.fixture=fixture

def active(arm):return arm in ("interpreter","bytecode")
def options(arm):
    return flags("native" if arm=="native" else "consolidated","fc_ir")|{
        "FC_TYPED_IR_MODE":"interpreted" if arm=="interpreter" else "bytecode" if arm!="native" else "",
        "FC_TYPED_IR_RETURN_TRANSFER":str(arm!="native").lower(),
        "FC_TYPED_IR_STANDALONE_TERMINALS":str(arm!="native").lower(),
        "FC_TYPED_IR_GENERAL_DISPATCH":str(active(arm)).lower(),
        "FC_TYPED_IR_COVERAGE":"true","FC_TYPED_IR_DIAGNOSTICS":"true"}
def metrics(c):
    raw=c.command("functioncompiler ir008")
    return {k:stat(raw,"ir069_"+k) for k in KEYS}
def delta(a,b):return {k:b[k]-a[k] for k in a}
def reset(c,n=3,gate=1):
    prior.reset(c,n,gate)
    c.command("scoreboard players set #dead fc_ir 0")
    c.command("data modify storage fc_ir:args nested set value {value:5}")
    c.command("data modify storage fc_ir:args items set value [{value:1},{value:2}]")
    for i in range(1,4):
        c.command(f"data modify entity @e[tag=fc061_{i},limit=1] data set value {{value:{i}}}")
    c.command("setblock 9 64 1 minecraft:chest")
    c.command("item replace block 9 64 1 container.0 with minecraft:stone 6")
def snap(c):
    return prior.snapshot(c)|{"#dead":prior.score(c,"#dead")}
def invoke(c,name,callback=False):
    target="function fc_ir:ir069_"+name+(" {value:4}" if name=="expanded" else "")
    if callback:target="execute store result score #result fc_ir store success score #success fc_ir run "+target
    return c.command(target)
def reload_case(c):
    import time
    work=base.RUNS/"ci-ir017-native"/"world/datapacks"/base.PACK/"data"
    (work/"fc_ir/tags/function/ir069_order.json").write_text(json.dumps({"values":["fc_ir:ir069_b","fc_ir:ir069_a"]}))
    (work/"fc_ir/function/ir069_load.mcfunction").write_text("scoreboard players set #loaded fc069_reload 2\n")
    c.command("reload")
    deadline=time.monotonic()+60
    while time.monotonic()<deadline:
        if base.nullable_score(c,"#loaded","fc069_reload")==2:break
        time.sleep(.25)
    else:raise AssertionError("reload completion not observed")
    reset(c);invoke(c,"reload_tag")
    state=snap(c);assert state["#order"]==21,state
    return state

def run(arm):
    base.options=lambda _:options(arm)
    p,c,l=base.start("native")
    r={"arm":arm,"status":"started","cases":{},"layouts":{},"witnesses":{}}
    try:
        assert "fixture_build=false" in c.command("functioncompiler status")
        prior.establish(c)
        for name in ROOTS:
            reset(c)
            before=metrics(c) if arm!="native" else None
            invoke(c,name)
            state=snap(c);r["cases"][name+"/full"]=state
            if name in EXPECTED:assert state["#order"]==EXPECTED[name],(name,state)
            assert state["#dead"]==0,(name,state)
            if arm!="native":
                m=delta(before,metrics(c));r["witnesses"][name]=m
                layout=c.command(f"functioncompiler coverage fc_ir:ir069_{name} 0")
                r["layouts"][name]=layout
                if name in LABELS:
                    label=LABELS[name] if active(arm) else "-"
                    assert "general_dispatch="+label in layout,(name,layout)
                if active(arm) and name in ("inline","storage_whole","storage_path","entity_path","block_path","block_whole","tag"):
                    assert m["entered"]==m["invoked"]==1,(name,m)
                if not active(arm):assert not any(m.values()),(name,m)
        scenarios=[(name,3,1,q,65536,False) for name in
                   ("tag","tag_inline","inline","storage_path","fanout","store_fanout","live_storage","return_nested","storage_noncompound")
                   for q in (1,2,3,4,5,6,8,12,16,32,65536)]
        scenarios += [(name,n,g,65536,65536,False) for name in ("guard","fanout","tag_fanout","store_fanout") for n,g in ((0,1),(1,1),(3,0))]
        scenarios += [(name,3,1,65536,limit,False) for name in ("fanout","tag_fanout","store_fanout") for limit in (1,2,3,4)]
        scenarios += [(name,3,1,q,65536,True) for name in ("inline","tag","tag_inline","storage_path","store","return_nested") for q in (4,12,65536)]
        for name,n,gate,q,limit,callback in scenarios:
            reset(c,n,gate)
            c.command(f"gamerule minecraft:max_command_sequence_length {q}")
            c.command(f"gamerule minecraft:max_command_forks {limit}")
            invoke(c,name,callback)
            c.command("gamerule minecraft:max_command_sequence_length 65536")
            c.command("gamerule minecraft:max_command_forks 65536")
            r["cases"][f"{name}/{n}/{gate}/{q}/{limit}/{callback}"]=snap(c)
        reset(c)
        before=metrics(c) if arm!="native" else None
        assert "trace" in c.command("debug function fc_ir:ir069_storage_path").lower()
        r["cases"]["trace"]=snap(c)
        if active(arm):
            m=delta(before,metrics(c));assert m["fallbacks"]==1 and m["invoked"]==0,m
        reset(c)
        b=Boundary(c,arm);assert "FC_EXEC started" in b.command("functioncompiler exec-census-start")
        invoke(c,"census")
        assert "overflow=0" in b.command("functioncompiler exec-census-stop")
        assert prior.score(c,"#order")==3
        r["cases"]["reload"]=reload_case(c)
        if arm!="native":
            m=metrics(c);r["metrics"]=m
            assert m["invoked"]==sum(m[k] for k in ("none","inline","storage","entity","block")),m
            assert m["path"]+m["whole"]==sum(m[k] for k in ("storage","entity","block")),m
            if active(arm):assert all(m[k]>0 for k in KEYS),m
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
    census=parse(dest.read_text(errors="replace"),"fc_ir")
    d=census["summary"]["dynamic"];assert d["visits"]==3 and d["native_ambiguous"]==0,(arm,d)
    if active(arm):
        assert d["boundary"]==3 and d["native"]==0 and census["runtime_deltas"]["ir069_invoked"]==1,(d,census["runtime_deltas"])
    elif arm=="control":assert d["boundary"]==2 and d["native"]==1,d
    else:assert d["native"]==3,d
    r["census_witness"]=d
    print("IR069_ARM "+json.dumps({"arm":arm,"cases":len(r["cases"]),"metrics":r.get("metrics"),"census":d}),flush=True)
    return r

def listener_run(arm):
    roots={
        "ir069_trigger":["function fc_ir:ir069_trigger_macro with storage fc_ir:args","scoreboard players operation #seen fc_ir = #ir013_mark fc_ir"],
        "ir069_cascade":["function fc_ir:ir069_chain_macro {value:1}","scoreboard players operation #seen fc_ir = #ir014_marker fc_ir"],
        "ir069_drop":["function fc_ir:ir069_drop_macro with storage fc_ir:args","scoreboard players add #ir014_input fc_aux 3"],
        "ir069_replace":["function fc_ir:ir069_replace_macro with storage fc_ir:args","scoreboard players operation #seen fc_ir = #ir014_input fc_aux"],
    }
    children={
        "ir069_trigger_macro":["$scoreboard players set #ir013_trigger fc_ir $(value)"],
        "ir069_chain_macro":["$scoreboard players set #ir014_chain fc_ir $(value)"],
        "ir069_drop_macro":["$scoreboard players set #ir014_drop fc_ir $(value)"],
        "ir069_replace_macro":["$scoreboard players set #ir014_recreate fc_ir $(value)"],
    }
    base.FUNCTIONS=roots|children|reentrant.CHILDREN|CHILDREN
    base.options=lambda _:options(arm)|{"FC_TYPED_IR_REENTRANT_TEST_OBSERVER":"true","FC_IR065_CENSUS":"false"}
    p,c,l=base.start("native");r={"arm":arm,"cases":{}}
    try:
        assert "fixture_build=true" in c.command("functioncompiler status")
        prior.establish(c)
        for name in roots:
            for q in (1,2,3,4,5,6,8,12,16,32,65536):
                reentrant.reset(c);c.command("data modify storage fc_ir:args value set value 1")
                before=stat(c.command("fc_ir013_status"),"reentrant_test_injections")
                c.command(f"gamerule minecraft:max_command_sequence_length {q}")
                c.command("function fc_ir:"+name)
                c.command("gamerule minecraft:max_command_sequence_length 65536")
                state=reentrant.snapshot(c)
                state["injections"]=stat(c.command("fc_ir013_status"),"reentrant_test_injections")-before
                r["cases"][f"{name}/{q}"]=state
                if q==65536:assert state["injections"]>0,(name,state)
        if arm!="native":
            r["metrics"]=metrics(c)
            if active(arm):assert r["metrics"]["invoked"]>0 and r["metrics"]["storage"]>0 and r["metrics"]["inline"]>0,r
            else:assert not any(r["metrics"].values()),r
        print("IR069_REENTRANT "+json.dumps({"arm":arm,"cases":len(r["cases"]),"metrics":r.get("metrics")}),flush=True)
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
    base.FUNCTIONS={"ir069_"+k:v for k,v in ROOTS.items()}|CHILDREN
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
