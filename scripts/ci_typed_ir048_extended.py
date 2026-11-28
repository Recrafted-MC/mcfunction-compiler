#!/usr/bin/env python3
"""IR048 extended native parity: world context, recursion, reload and exact trace."""
from __future__ import annotations
import json
import re
import time
import hashlib
import ci_typed_ir048 as initial
from ci_typed_ir013 import stat

base = initial.base
OUT = base.ROOT / "build/reports/COMPILER-IR-048-EXTENDED"
P = initial.P
NS = "fc_ir:" + P
DIM = "minecraft:the_nether"
OVER = "minecraft:overworld"
SEL = "@e[type=minecraft:marker,tag=fc048_ext_nether]"
LOCAL = "@e[type=minecraft:marker,tag=fc048_1]"
ALL = "@e[type=minecraft:marker,tag=fc048_ext_pair,sort=nearest]"
SCORES = ("#world_over","#world_nether","#world_pos","#world_rot","#depth",
          "#unwind","#after_ext","#reload_value","#epoch")
FUNCTIONS = {
    P+"ext_at": [f"execute as {SEL} at @s run function {NS}ext_child"],
    P+"ext_as": [f"execute as {SEL} if score @s fc_ir matches 9 run function {NS}ext_child"],
    P+"ext_pair": [f"execute as {ALL} at @s run function {NS}ext_child"],
    P+"ext_child": [
        "scoreboard players add @s fc_hits 1",
        f"execute if dimension {OVER} run scoreboard players add #world_over fc_ir 1",
        f"execute if dimension {DIM} run scoreboard players add #world_nether fc_ir 1",
        "execute if block ~ ~ ~ minecraft:gold_block run scoreboard players add #world_pos fc_ir 1",
        "execute if block ^ ^ ^1 minecraft:diamond_block run scoreboard players add #world_rot fc_ir 1",
    ],
    P+"ext_rec_root": [
        f"execute as {LOCAL} at @s run function {NS}ext_rec",
        "scoreboard players add #after_ext fc_ir 1",
    ],
    P+"ext_rec": [
        "scoreboard players add #depth fc_ir 1",
        f"execute if score #depth fc_ir matches ..3 as @s at @s run function {NS}ext_rec",
        "scoreboard players add #unwind fc_ir 1",
    ],
    P+"ext_reload": [f"execute as {LOCAL} at @s run function {NS}ext_reload_child"],
    P+"ext_reload_child": ["scoreboard players add #reload_value fc_ir 1"],
    P+"ext_reload_alternate": ["scoreboard players add #reload_value fc_ir 99"],
    P+"ext_epoch": ["scoreboard players set #epoch fc_ir 1"],
}
ROOTS=("ext_at","ext_as","ext_pair","ext_rec_root","ext_rec","ext_reload")

def score(client, name, objective="fc_ir"):
    # scoreboard players get requires a statically single-target selector.
    # Do not constrain the dispatch selectors themselves.
    if name in (SEL,LOCAL): name=name[:-1]+",limit=1]"
    return initial.score(client,name,objective)

def metrics(client):
    reply=client.command("functioncompiler ir008")
    return {k:stat(reply,k) for k in initial.KEYS}

def poll(client, key, value, action, timeout=30):
    deadline=time.monotonic()+timeout
    while True:
        reply=client.command(action)
        actual=score(client,key)
        if actual==value: return
        if time.monotonic()>deadline:
            raise AssertionError(f"readiness {key}: wanted {value}, got {actual}, reply={reply!r}")
        time.sleep(.1)

def setup(client):
    initial.establish(client)
    client.command(f"execute in {DIM} run forceload add 0 0")
    client.command("scoreboard players set #nether_ready fc_ir 0")
    deadline=time.monotonic()+40
    while True:
        client.command(f"execute in {DIM} run setblock 10 64 1 minecraft:gold_block")
        client.command(f"execute in {DIM} store success score #nether_ready fc_ir run execute if block 10 64 1 minecraft:gold_block")
        if score(client,"#nether_ready")==1: break
        if time.monotonic()>deadline: raise AssertionError("nether block unavailable")
        time.sleep(.1)
    client.command(f"execute in {DIM} run setblock 10 64 2 minecraft:diamond_block")
    reply=client.command(f'execute in {DIM} run summon minecraft:marker 10 64 1 {{Tags:["fc048_ext_nether","fc048_ext_pair"],Rotation:[0f,0f]}}')
    # A successful native selector from overworld must resolve the nether entity.
    client.command("scoreboard players set #nether_entity fc_ir 0")
    poll(client,"#nether_entity",1,
         f"execute as {SEL} at @s if dimension {DIM} run scoreboard players set #nether_entity fc_ir 1")
    client.command("scoreboard players set #nether_count fc_ir 0")
    client.command(f"execute as {SEL} run scoreboard players add #nether_count fc_ir 1")
    assert score(client,"#nether_count")==1,"nether fixture must be unique"
    client.command(f"scoreboard players set {SEL} fc_ir 9")
    assert score(client,SEL)==9,reply
    client.command(f"tag {LOCAL} add fc048_ext_pair")

def reset(client):
    initial.reset(client,0,1)
    for h in SCORES: client.command(f"scoreboard players set {h} fc_ir 0")
    client.command(f"scoreboard players set {SEL} fc_hits 0")

def snapshot(client):
    return {h:score(client,h) for h in SCORES} | {
        "local_hits":score(client,LOCAL,"fc_hits"),
        "nether_hits":score(client,SEL,"fc_hits")}

def call(client,name,quota=65536):
    initial.invoke(client,name,quota)

def check_subset(state,want):
    assert all(state[k]==v for k,v in want.items()), (state,want)

def check_layouts(client,mode):
    if mode=="native": return {}
    expected=int(mode in initial.MODES[2:])
    result={}
    for name in ROOTS:
        ledger=client.command("functioncompiler ir016 "+NS+name)
        assert stat(ledger,"typed_context_calls")==expected,ledger
        if expected: assert "H" in ledger and "direct_candidate=false" in ledger,ledger
        result[name]=ledger
    return result

def trace(client,work,mode,name):
    before=metrics(client) if mode in initial.MODES[2:] else None
    reply=client.command("debug function "+NS+name)
    match=re.search(r"(debug-trace-[\w.-]+\.txt)",reply)
    assert match,reply
    paths=list(work.rglob(match.group(1)))
    assert len(paths)==1,(reply,paths)
    data=paths[0].read_bytes()
    assert data.strip() and NS+"ext_child" in data.decode("utf-8"),reply
    if before is not None:
        assert metrics(client)["ir048_fallbacks"]>before["ir048_fallbacks"]
    (OUT/f"{mode}-{name}.trace.txt").write_bytes(data)
    return hashlib.sha256(data).hexdigest()

def reload(client,work,epoch,root,target,child):
    folder=work/"world/datapacks"/base.PACK/"data/fc_ir/function"
    (folder/f"{P}ext_reload.mcfunction").write_text(root+"\n")
    (folder/f"{P}{target}.mcfunction").write_text(child+"\n")
    (folder/f"{P}ext_epoch.mcfunction").write_text(f"scoreboard players set #epoch fc_ir {epoch}\n")
    client.command("scoreboard players set #epoch fc_ir 0")
    reply=client.command("reload")
    poll(client,"#epoch",epoch,"function "+NS+"ext_epoch",timeout=60)
    return reply

def run(mode):
    proc,client,log=base.start(mode)
    work=base.RUNS/("ci-ir019-"+mode)
    r={"mode":mode,"status":"started","cases":{},"trace":{},"layouts":{}}
    enabled=mode in initial.MODES[2:]
    try:
        setup(client)
        r["layouts"]["initial"]=check_layouts(client,mode)
        cases=r["cases"]
        for name,want in (
            ("ext_at",{"#world_nether":1,"#world_over":0,"#world_pos":1,"#world_rot":1,"local_hits":0,"nether_hits":1}),
            ("ext_as",{"#world_over":1,"#world_nether":0,"#world_pos":0,"#world_rot":0,"local_hits":0,"nether_hits":1}),
            ("ext_pair",{"#world_over":1,"#world_nether":1,"#world_pos":2,"#world_rot":2,"local_hits":1,"nether_hits":1}),
        ):
            reset(client)
            before=metrics(client) if enabled else None
            call(client,name)
            cases[name]=snapshot(client)
            check_subset(cases[name],want)
            if enabled:
                k="ir048_multi" if name=="ext_pair" else "ir048_single"
                assert metrics(client)[k]>before[k],(name,before,metrics(client))
        for quota in initial.QUOTAS:
            reset(client)
            client.command(f"gamerule minecraft:max_command_sequence_length {quota}")
            assert re.search(rf"\b{quota}\b",client.command("gamerule minecraft:max_command_sequence_length"))
            call(client,"ext_rec_root",quota)
            client.command("gamerule minecraft:max_command_sequence_length 65536")
            cases[f"rec/{quota}"]=snapshot(client)
            if quota==65536: check_subset(cases[f"rec/{quota}"],{"#depth":4,"#unwind":4,"#after_ext":1})
        reset(client)
        r["trace"]["ext_at"]=trace(client,work,mode,"ext_at")
        cases["trace"]=snapshot(client)
        check_subset(cases["trace"],{"#world_nether":1,"nether_hits":1})
        reset(client)
        call(client,"ext_reload")
        cases["reload/initial"]=snapshot(client)
        check_subset(cases["reload/initial"],{"#reload_value":1})
        for epoch,selector,target,value in ((2,SEL,"ext_reload_alternate",7),(3,LOCAL,"ext_reload_child",13)):
            # Change the parsed selector, target and callee body; stale plans or
            # stale function resolution must not survive either reload.
            reset(client)
            before=metrics(client) if enabled else None
            r.setdefault("reload_replies",[]).append(reload(
                client,work,epoch,
                f"execute as {selector} at @s run function {NS}{target}",target,
                f"scoreboard players add #reload_value fc_ir {value}\nscoreboard players add @s fc_hits 1"))
            r["layouts"][str(epoch)]=check_layouts(client,mode)
            call(client,"ext_reload")
            cases[f"reload/{epoch}"]=snapshot(client)
            check_subset(cases[f"reload/{epoch}"],{"#epoch":epoch,"#reload_value":value,
                          "nether_hits":int(epoch==2),"local_hits":int(epoch==3)})
            if enabled:
                after=metrics(client)
                assert after["ir048_lowered"]>before["ir048_lowered"],(before,after)
                assert after["ir048_single"]>before["ir048_single"],(before,after)
        r["counts"]=metrics(client) if mode!="native" else None
        if mode=="old_bytecode": assert not any(r["counts"].values()),r["counts"]
        r["status"]="accepted"
        print("IR048_EXT_ARM "+json.dumps({"mode":mode,"cases":len(cases),"trace":r["trace"],"counts":r["counts"]}),flush=True)
        return r
    except BaseException as e:
        r.update(status="invalid",error=repr(e))
        raise
    finally:
        base.stop(proc,client,log)
        (OUT/f"{mode}.json").write_text(json.dumps(r,indent=2)+"\n")

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    base.OUT=OUT
    base.FUNCTIONS=initial.ROOTS|initial.CHILDREN|FUNCTIONS
    base.options=initial.options
    result={"status":"started","arms":[],"production_promotion":False}
    try:
        for mode in initial.MODES:
            arm=run(mode)
            result["arms"].append(arm)
            oracle=result["arms"][0]
            assert arm["cases"]==oracle["cases"],{k:(v,arm["cases"].get(k)) for k,v in oracle["cases"].items() if v!=arm["cases"].get(k)}
            assert arm["trace"]==oracle["trace"],(oracle["trace"],arm["trace"])
        result.update(status="accepted",cases_per_arm=len(oracle["cases"]),exact_trace_parity=True)
        print("IR048_EXT_SUMMARY "+json.dumps({k:v for k,v in result.items() if k!="arms"}),flush=True)
    except BaseException as e:
        result.update(status="invalid",error=repr(e))
        raise
    finally:
        (OUT/"results.json").write_text(json.dumps(result,indent=2)+"\n")

if __name__=="__main__":
    main()
