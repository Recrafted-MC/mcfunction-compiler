"""Regression coverage for the C0B1 source ZIP offset mutation."""
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from ir078_bellows_spatial_artifact import replace_entry, CLASS

class ReplaceEntryTest(unittest.TestCase):
    def test_changed_offsets_and_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/"original.jar"
            target=Path(tmp)/"patched.jar"
            payloads={"META-INF/MANIFEST.MF":b"Manifest-Version: 1.0\n",
                      CLASS:b"original class",
                      "later.class":bytes(range(256))*4,
                      "LICENSE":b"MIT"}
            with zipfile.ZipFile(source,"w") as z:
                z.comment=b"original archive comment"
                for name,data in payloads.items():
                    info=zipfile.ZipInfo(name,(2024,1,2,3,4,6))
                    info.compress_type=zipfile.ZIP_DEFLATED if name!="later.class" else zipfile.ZIP_STORED
                    info.external_attr=0o100644<<16
                    info.comment=b"entry comment"
                    z.writestr(info,data)
            before=hashlib.sha256(source.read_bytes()).hexdigest()
            replacement=bytes(range(256))*64
            self.assertEqual(replace_entry(source,target,CLASS,replacement),payloads[CLASS])
            self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(),before)
            with zipfile.ZipFile(source) as a,zipfile.ZipFile(target) as b:
                self.assertNotEqual(a.getinfo("later.class").header_offset,b.getinfo("later.class").header_offset)
                self.assertEqual(a.namelist(),b.namelist())
                self.assertEqual(a.comment,b.comment)
                self.assertEqual([n for n in a.namelist() if a.read(n)!=b.read(n)],[CLASS])
                self.assertEqual(b.read(CLASS),replacement)
                self.assertIsNone(a.testzip())
                self.assertIsNone(b.testzip())
                for x,y in zip(a.infolist(),b.infolist()):
                    for field in ("date_time","compress_type","external_attr","comment"):
                        self.assertEqual(getattr(x,field),getattr(y,field),(x.filename,field))
    def test_reject_same_archive_and_identical_replacement(self):
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/"a.jar";target=Path(tmp)/"b.jar"
            with zipfile.ZipFile(source,"w") as z:z.writestr(CLASS,b"original")
            with self.assertRaises(AssertionError):replace_entry(source,source,CLASS,b"modified")
            with self.assertRaises(AssertionError):replace_entry(source,target,CLASS,b"original")
            self.assertFalse(target.exists())
    def test_reject_signed_and_duplicate_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/"a.jar";target=Path(tmp)/"b.jar"
            with zipfile.ZipFile(source,"w") as z:
                z.writestr(CLASS,b"original")
                z.writestr("META-INF/SIGNATURE.SF",b"signature")
            with self.assertRaises(AssertionError):replace_entry(source,target,CLASS,b"modified")
            self.assertFalse(target.exists())
            import warnings
            with warnings.catch_warnings():
                warnings.simplefilter("ignore",UserWarning)
                with zipfile.ZipFile(source,"w") as z:
                    z.writestr(CLASS,b"original")
                    z.writestr(CLASS,b"duplicate")
            with self.assertRaises(AssertionError):replace_entry(source,target,CLASS,b"modified")
            self.assertFalse(target.exists())

if __name__=="__main__":unittest.main()
