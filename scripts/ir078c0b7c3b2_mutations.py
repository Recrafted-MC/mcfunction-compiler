from ir078c0b7c3b2_suite import pair,run_selector,wait_loaded,setphase
from ci_typed_ir078c0b7b2 import read_count

def mutations(prior,c,window,sem):
    pairs=[]
    wide="@e[type=minecraft:marker,tag=fc_c3b2_move,x=-16,y=-32,z=-16,dx=240,dy=160,dz=240]"
    c.command('summon minecraft:marker 200.5 72.5 200.5 {Tags:["fc_c3b2","fc_c3b2_move"]}')
    pairs.append(pair(prior,c,window,"move_initial",wide,expected=1))
    moves=[
        ("move_same","201.5 73.5 201.5"),
        ("move_x_pos","216.5 73.5 201.5"),
        ("move_y_pos","216.5 88.5 201.5"),
        ("move_z_pos","216.5 88.5 216.5"),
        ("move_x_neg","-8.5 88.5 216.5"),
        ("move_y_neg","-8.5 -17.5 216.5"),
        ("move_z_neg","-8.5 -17.5 -8.5")
    ]
    for name,pos in moves:
        setphase(prior,window,name)
        c.command(f"tp @e[type=minecraft:marker,tag=fc_c3b2_move,limit=1] {pos}")
        pairs.append(pair(prior,c,window,name,wide,expected=1))

    c.command('execute in minecraft:the_nether run summon minecraft:armor_stand 200.5 72.5 200.5 {NoGravity:1b,Invulnerable:1b,Tags:["fc_c3b2","fc_c3b2_nether_anchor"]}')
    nether="@e[type=minecraft:marker,tag=fc_c3b2_move,x=192,y=64,z=192,dx=17,dy=17,dz=17]"
    setphase(prior,window,"native_nether_warm")
    run_selector(prior,c,nether,"minecraft:the_nether")
    setphase(prior,window,"move_dimension_to_nether")
    c.command("execute in minecraft:overworld as @e[type=minecraft:marker,tag=fc_c3b2_move,limit=1] in minecraft:the_nether run tp @s 200.5 72.5 200.5")
    pairs.append(pair(prior,c,window,"dimension_overworld_absent",wide,expected=0))
    pairs.append(pair(prior,c,window,"dimension_nether_present",nether,"minecraft:the_nether",expected=1))
    setphase(prior,window,"move_dimension_to_overworld")
    c.command("execute in minecraft:the_nether as @e[type=minecraft:marker,tag=fc_c3b2_move,limit=1] in minecraft:overworld run tp @s -8.5 -17.5 -8.5")
    pairs.append(pair(prior,c,window,"dimension_return_overworld",wide,expected=1))
    pairs.append(pair(prior,c,window,"dimension_return_nether_absent",nether,"minecraft:the_nether",expected=0))

    dup_box="@e[type=minecraft:marker,x=224,y=72,z=200,dx=2,dy=2,dz=2]"
    setphase(prior,window,"native_duplicate_warm")
    run_selector(prior,c,dup_box)
    c.command('summon minecraft:marker 224.5 72.5 200.5 {UUID:[I;2012,1200,3,42],Tags:["fc_c3b2","fc_c3b2_dup1"]}')
    c.command('summon minecraft:marker 224.5 72.5 200.5 {UUID:[I;2012,1200,3,42],Tags:["fc_c3b2","fc_c3b2_dup2"]}')
    pairs.append(pair(prior,c,window,"duplicate_uuid_kept","@e[type=minecraft:marker,tag=fc_c3b2_dup1,x=224,y=72,z=200,dx=2,dy=2,dz=2]",expected=1))
    pairs.append(pair(prior,c,window,"duplicate_uuid_rejected","@e[type=minecraft:marker,tag=fc_c3b2_dup2,x=224,y=72,z=200,dx=2,dy=2,dz=2]",expected=0))

    setphase(prior,window,"active_bypass_typed")
    bypass_count=run_selector(prior,c,sem["wide_selector"])
    if bypass_count<1: raise AssertionError("bypass fixture lost target result")
    pairs.append(pair(prior,c,window,"raw_all_instances_exposure",sem["wide_selector"],
                      native_phase="native_expose_all_baseline",active_phase="active_expose_all"))
    pairs.append(pair(prior,c,window,"raw_typed_list_exposure",sem["wide_selector"],
                      native_phase="native_expose_typed_baseline",active_phase="active_expose_typed"))

    # Persist and reload a remote section containing the same UUID.
    c.command("forceload add 1024 1024")
    if not wait_loaded(prior,c,1025,72,1025): raise AssertionError("remote chunk failed to load")
    unload_sel="@e[type=minecraft:marker,tag=fc_c3b2_unload,x=1024,y=72,z=1024,dx=2,dy=2,dz=2]"
    c.command('summon minecraft:marker 1024.5 72.5 1024.5 {UUID:[I;2012,1200,3,43],Tags:["fc_c3b2","fc_c3b2_unload"]}')
    if read_count(c,unload_sel)!=1: raise AssertionError("unload marker setup failed")
    uuid_before=c.command(f"data get entity {unload_sel} UUID")
    pairs.append(pair(prior,c,window,"unload_before",unload_sel,expected=1))
    setphase(prior,window,"unload_forceload_remove")
    c.command("forceload remove 1024 1024")
    import time
    deadline=time.time()+45
    while time.time()<deadline:
        is_unloaded=wait_loaded(prior,c,1025,72,1025,wanted=False,timeout=1)
        count=read_count(c,unload_sel)
        if is_unloaded and count==0: break
        time.sleep(.25)
    else: raise AssertionError("remote chunk/entity did not unload")
    setphase(prior,window,"unload_forceload_restore")
    c.command("forceload add 1024 1024")
    if not wait_loaded(prior,c,1025,72,1025): raise AssertionError("remote chunk failed to reload")
    if read_count(c,unload_sel)!=1: raise AssertionError("same-UUID entity did not reload")
    uuid_after=c.command(f"data get entity {unload_sel} UUID")
    if uuid_before!=uuid_after: raise AssertionError("UUID changed across reload")
    pairs.append(pair(prior,c,window,"unload_after",unload_sel,expected=1))

    # A fresh section is mutated without any selector query; it must remain
    # absent from the weak summary map until a later query materializes it.
    c.command("forceload add 240 240")
    if not wait_loaded(prior,c,241,72,241): raise AssertionError("no-query chunk failed to load")
    setphase(prior,window,"no_query_spawn")
    c.command('summon minecraft:marker 240.5 72.5 240.5 {Tags:["fc_c3b2","fc_c3b2_noquery"]}')
    setphase(prior,window,"native_noquery_probe")
    run_selector(prior,c,sem["narrow_selector"])
    return {"pairs":pairs,"bypass_count":bypass_count,
            "uuid_before":str(uuid_before),"uuid_after":str(uuid_after)}
