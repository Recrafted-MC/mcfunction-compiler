import math
from ir078c0b7c3b2_suite import pair,run_selector,wait_loaded,setphase
from ci_typed_ir078c0b7b2 import read_count

def semantics(prior,c,window):
    pairs=[]
    anchors=[
        (200.5,72.5,200.5,"src"),(216.5,72.5,200.5,"xpos"),
        (216.5,88.5,200.5,"ypos"),(216.5,88.5,216.5,"zpos"),
        (-8.5,88.5,216.5,"xneg"),(-8.5,-17.5,216.5,"yneg"),
        (-8.5,-17.5,-8.5,"zneg"),(224.5,72.5,200.5,"uuid")
    ]
    chunks={(math.floor(x/16)*16,math.floor(z/16)*16) for x,y,z,_ in anchors}
    for cx,cz in sorted(chunks): c.command(f"forceload add {cx} {cz}")
    c.command("execute in minecraft:the_nether run forceload add 192 192")
    for cx,cz in sorted(chunks):
        if not wait_loaded(prior,c,cx+1,72,cz+1): raise AssertionError(f"fixture chunk failed {cx},{cz}")
    if not wait_loaded(prior,c,193,72,193): raise AssertionError("Nether fixture chunk failed")
    for x,y,z,label in anchors:
        c.command(f'summon minecraft:armor_stand {x} {y} {z} {{NoGravity:1b,Invulnerable:1b,Tags:["fc_c3b2","fc_c3b2_anchor_{label}"]}}')
    c.command('summon minecraft:marker 216.5 72.5 200.5 {Tags:["fc_c3b2","fc_c3b2_target"]}')
    c.command('summon minecraft:zombie 232.5 72.5 200.5 {NoAI:1b,NoGravity:1b,Silent:1b,PersistenceRequired:1b,Tags:["fc_c3b2","fc_c3b2_undead"]}')
    if read_count(c,"@e[type=minecraft:marker,tag=fc_c3b2_target]")!=1: raise AssertionError("target marker setup failed")
    narrow="@e[type=minecraft:marker,tag=fc_c3b2_target,x=200,y=72,z=200,dx=17,dy=2,dz=2]"
    wide="@e[type=minecraft:marker,tag=fc_c3b2_target,x=-16,y=-32,z=-16,dx=240,dy=160,dz=240]"
    setphase(prior,window,"native_identity_scan")
    if run_selector(prior,c,narrow)!=1: raise AssertionError("identity scan trigger failed")
    setphase(prior,window,"native_detached_fixtures")
    if run_selector(prior,c,narrow)!=1: raise AssertionError("detached fixture trigger failed")
    pairs.append(pair(prior,c,window,"warm_wide",wide,expected=1))
    pairs.append(pair(prior,c,window,"marker_mixed",narrow,expected=1))
    pairs.append(pair(prior,c,window,"creeper_absent","@e[type=minecraft:creeper,x=200,y=72,z=200,dx=17,dy=2,dz=2]",expected=0))
    pairs.append(pair(prior,c,window,"marker_limit1",narrow[:-1]+",limit=1]",expected=1))
    pairs.append(pair(prior,c,window,"marker_nearest",narrow[:-1]+",sort=nearest,limit=1]",expected=1))
    pairs.append(pair(prior,c,window,"marker_furthest",narrow[:-1]+",sort=furthest,limit=1]",expected=1))
    pairs.append(pair(prior,c,window,"negative_type","@e[type=!minecraft:marker,x=200,y=72,z=200,dx=17,dy=2,dz=2]"))
    pairs.append(pair(prior,c,window,"entity_type_tag","@e[type=#minecraft:undead,x=232,y=72,z=200,dx=2,dy=2,dz=2]"))
    if pairs[-1]["native_count"]<1: raise AssertionError("undead tag did not select zombie")
    pairs.append(pair(prior,c,window,"any_entity","@e[x=200,y=72,z=200,dx=17,dy=2,dz=2]"))
    pairs.append(pair(prior,c,window,"nonspatial_exact","@e[type=minecraft:marker,tag=fc_c3b2_target]",expected=1))
    player_sel="@e[type=minecraft:player,x=199,y=71,z=199,dx=3,dy=3,dz=3]"
    c.command("tick freeze")
    setphase(prior,window,"native_player_setup")
    player_trigger="@e[type=minecraft:marker,tag=fc_c3b2_target,x=216,y=72,z=200,dx=1,dy=2,dz=1]"
    if run_selector(prior,c,player_trigger)!=1: raise AssertionError("player setup trigger failed")
    if run_selector(prior,c,player_sel)!=1: raise AssertionError("synthetic ServerPlayer setup failed")
    pairs.append(pair(prior,c,window,"player_spatial",player_sel,expected=1,trace=False))
    pairs.append(pair(prior,c,window,"player_nonspatial","@e[type=minecraft:player]",expected=1,trace=False))
    pairs.append(pair(prior,c,window,"player_all","@a",expected=1,trace=False))
    pairs.append(pair(prior,c,window,"player_nearest","@p",expected=1,trace=False))
    setphase(prior,window,"active_player_cleanup")
    run_selector(prior,c,narrow)
    if read_count(c,"@e[type=minecraft:player]")!=0: raise AssertionError("synthetic player cleanup failed")
    c.command("tick unfreeze")
    pairs.append(pair(prior,c,window,"visibility_hidden",narrow,expected=0,native_phase="native_visibility_hide",active_phase="active_visibility_hide"))
    pairs.append(pair(prior,c,window,"visibility_restored",narrow,expected=1,native_phase="native_visibility_show",active_phase="active_visibility_show"))
    return {"pairs":pairs,"wide_selector":wide,"narrow_selector":narrow,"chunks":sorted(chunks)}
