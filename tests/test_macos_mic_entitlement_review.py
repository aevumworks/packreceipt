import hashlib
import io
import plistlib
from pathlib import Path
import struct
import tarfile
import tempfile
import unittest

from examples.macos_mic_entitlement_review import AUDIO,review,signature


def executable(audio,runtime=True):
    cd=struct.pack(">4I",0xfade0c02,16,0x20400,0x10000 if runtime else 0)
    ent=plistlib.dumps({AUDIO:audio})
    ent=struct.pack(">2I",0xfade7171,len(ent)+8)+ent
    b=struct.pack(">7I",0xfade0cc0,28+len(cd)+len(ent),2,0,28,5,28+len(cd))+cd+ent
    return struct.pack("<8I",0xfeedfacf,0x100000c,0,2,1,16,0,0)+struct.pack("<4I",0x1d,16,48,len(b))+b


class MachMicTests(unittest.TestCase):
    def test_thin_fixture_flags_and_entitlements_independent(self):
        for audio in (True,False):
            for runtime in (True,False):
                result=signature(executable(audio,runtime))
                self.assertEqual(result["xml_audio_input_true"],audio)
                self.assertEqual(result["primary_hardened_runtime"],runtime)
        with self.assertRaises(ValueError):signature(executable(True)[:-3])

    def test_pinned_archive_purpose_and_executable_binding(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"app.tar.gz";bundle="Example.app"
            with tarfile.open(path,"w:gz") as tar:
                for name,data in {"Contents/Info.plist":plistlib.dumps({"CFBundleExecutable":"Example","CFBundleIdentifier":"fixture","NSMicrophoneUsageDescription":"Fictional microphone consent"}),
                                  "Contents/MacOS/Example":executable(True)}.items():
                    info=tarfile.TarInfo(bundle+"/"+name);info.size=len(data);tar.addfile(info,io.BytesIO(data))
            pin=hashlib.sha256(path.read_bytes()).hexdigest()
            result=review(path,pin,[bundle])
            self.assertTrue(result["bundles"][0]["purpose_string_present"])
            self.assertTrue(result["bundles"][0]["xml_audio_input_true"])
            self.assertFalse(result["signature_verified"])
            with self.assertRaises(ValueError):review(path,"0"*64,[bundle])
