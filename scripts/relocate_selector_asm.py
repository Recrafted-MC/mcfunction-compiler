#!/usr/bin/env python3
"""Relocate only the disposable selector agent's ASM, never game ASM."""
import hashlib
from pathlib import Path
import struct
import sys
import zipfile
OLD=b"org/objectweb/asm"
NEW=b"ir0/selectorx/asm"
OLD_DOT=OLD.replace(b"/",b".")
NEW_DOT=NEW.replace(b"/",b".")
def relocate_class(data):
    assert data[:4]==b"\xca\xfe\xba\xbe"
    count=struct.unpack_from(">H",data,8)[0]
    out=bytearray(data[:10]);p=10;i=1
    sizes={3:4,4:4,5:8,6:8,7:2,8:2,9:4,10:4,11:4,12:4,15:3,16:2,17:4,18:4,19:2,20:2}
    while i<count:
        tag=data[p];p+=1;out.append(tag)
        if tag==1:
            n=struct.unpack_from(">H",data,p)[0];p+=2
            value=data[p:p+n].replace(OLD,NEW).replace(OLD_DOT,NEW_DOT);p+=n
            out.extend(struct.pack(">H",len(value)));out.extend(value)
        else:
            n=sizes[tag];out.extend(data[p:p+n]);p+=n
            if tag in (5,6):i+=1
        i+=1
    out.extend(data[p:])
    return bytes(out)
def relocate(src,dest):
    dest.parent.mkdir(parents=True,exist_ok=True)
    classes=0
    with zipfile.ZipFile(src) as source,zipfile.ZipFile(dest,"w",zipfile.ZIP_DEFLATED) as target:
        for item in source.infolist():
            if item.is_dir():continue
            name=item.filename
            if name.startswith("org/objectweb/asm/") and name.endswith(".class"):
                target.writestr(name.replace(OLD.decode(),NEW.decode()),relocate_class(source.read(item)))
                classes+=1
            elif "LICENSE" in name.upper() or "NOTICE" in name.upper():
                target.writestr(name,source.read(item))
    with zipfile.ZipFile(dest) as z:
        assert classes>30 and "ir0/selectorx/asm/ClassReader.class" in z.namelist()
        assert not any(n.startswith("org/objectweb/asm/") for n in z.namelist())
        for n in z.namelist():
            if n.endswith(".class"):
                assert OLD not in z.read(n) and OLD_DOT not in z.read(n),n
    print("IR078_RELOCATED_ASM",classes,hashlib.sha256(src.read_bytes()).hexdigest(),hashlib.sha256(dest.read_bytes()).hexdigest(),flush=True)
if __name__=="__main__":relocate(Path(sys.argv[1]),Path(sys.argv[2]))
