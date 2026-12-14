#!/usr/bin/env python3
"""Extend the immutable C3A capture audit to Lithium's actual internal hooks."""
import re,sys
from pathlib import Path
import audit_ir078c0b7c3b3_ownership as audit

audit.OUT=Path("build/reports/COMPILER-IR-078C0B7C3B3-contract")
audit.CLASSES={
    "ClassInstanceMultiMap":("localvar","handler","createAllOfGroupType","lithium$getAllOfGroupType"),
    "EntitySection":("directIterator","handler","getCollection"),
    "Entity":("setId","assign","getId","equals"),
}
def blocks(dis,names):
    lines=dis.splitlines()
    starts=[i for i,l in enumerate(lines) if re.match(r"^  \S.*\(.*\).*;\s*$",l)]
    out=[]
    for j,i in enumerate(starts):
        if any(n in lines[i] for n in names):
            out.append("\n".join(lines[i:starts[j+1] if j+1<len(starts) else len(lines)]).rstrip())
    return out
audit.method_blocks=blocks
audit.run(sys.argv[1],Path(sys.argv[2]))
