"""Execute the exact mod installation branch with a fake pinned JAR."""
import ast
from pathlib import Path
import tempfile
import unittest
import shutil
import hashlib
from types import SimpleNamespace
from unittest.mock import patch
import sys

class ModInstallTest(unittest.TestCase):
    def test_mod_install_does_not_overwrite_ore_coordinates(self):
        tree=ast.parse((Path(__file__).resolve().parents[1]/"scripts/run_veinminer_profile.py").read_text())
        branches=[n for n in ast.walk(tree) if isinstance(n,ast.If)
                  and any(isinstance(x,ast.ImportFrom) and x.module=="ir078_bellows_spatial_artifact" for x in ast.walk(n))]
        branch=min(branches,key=lambda n:len(list(ast.walk(n))))
        code=compile(ast.Module(body=[branch],type_ignores=[]),"<mod install branch>","exec")
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);mods=root/"pins";mods.mkdir()
            (mods/"lithium.jar").write_bytes(b"test lithium")
            (mods/"bellows.jar").write_bytes(b"original bellows")
            replacement=root/"replacement.jar";replacement.write_bytes(b"delegate")
            def selected(p):return replacement if p.name=="bellows.jar" else p
            module=SimpleNamespace(selected=selected)
            for stack in ("lithium","lb113"):
                work=root/stack;work.mkdir()
                source=(1,64,1)
                scope=dict(args=SimpleNamespace(stack=stack),work=work,MODS_DIR=mods,
                           STACK_MODS={"lithium":["l"],"lb113":["l","b"]},MODS={"l":("lithium.jar",None),"b":("bellows.jar",None)},
                           shutil=shutil,sha256=lambda p:hashlib.sha256(p.read_bytes()).hexdigest(),source=source)
                with patch.dict(sys.modules,{"ir078_bellows_spatial_artifact":module}):
                    exec(code,scope)
                self.assertEqual(scope["source"],source)
                self.assertEqual((work/"mods/lithium.jar").read_bytes(),b"test lithium")
                if stack=="lb113":self.assertEqual((work/"mods/bellows.jar").read_bytes(),b"delegate")
if __name__=="__main__":unittest.main()
