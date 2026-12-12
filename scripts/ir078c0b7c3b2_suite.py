import time
from ci_typed_ir078c0b7c1 import setphase as _setphase
from ci_typed_ir078c0b7b2 import read_count

def setphase(prior,window,name):
    _setphase(window,name)

def run_selector(prior,c,selector,dimension=None):
    prior.setscore(c,"#c3b2",0)
    command=f"execute as {selector} run scoreboard players add #c3b2 fc_ir 1"
    if dimension:
        command=f"execute in {dimension} run {command}"
    c.command(command)
    return prior.score(c,"#c3b2")

def wait_loaded(prior,c,x,y,z,wanted=True,timeout=45):
    deadline=time.time()+timeout
    while time.time()<deadline:
        prior.setscore(c,"#c3b2load",0)
        c.command(f"execute store success score #c3b2load fc_ir run execute if loaded {x} {y} {z}")
        if (prior.score(c,"#c3b2load")==1)==wanted:
            return True
        time.sleep(.25)
    return False

def pair(prior,c,window,name,selector,dimension=None,expected=None,
         native_phase=None,active_phase=None,trace=True):
    np=native_phase or ("native_"+name)
    ap=active_phase or ("active_"+name)
    setphase(prior,window,np)
    n=run_selector(prior,c,selector,dimension)
    setphase(prior,window,ap)
    a=run_selector(prior,c,selector,dimension)
    if n!=a:
        raise AssertionError(f"{name}: native/active result mismatch {n}!={a}")
    if expected is not None and n!=expected:
        raise AssertionError(f"{name}: expected {expected}, got {n}")
    return {"name":name,"selector":selector,"dimension":dimension,
            "native_phase":np,"active_phase":ap,"native_count":n,
            "active_count":a,"trace_expected":trace}
