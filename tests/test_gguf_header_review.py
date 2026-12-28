import tempfile
import unittest
from pathlib import Path
from examples.gguf_header_review import inspect_bytes,inspect_file
from examples.public_gguf_header_replay import fixture

class GGUFHeaderTests(unittest.TestCase):
    def test_complete_and_ranges(self):
        b=fixture()
        report=inspect_bytes(b,len(b))
        self.assertEqual(report["declared_tensor_payload_bytes"],32)
        self.assertEqual(report["tail_bytes"],0)
        for off in (0,17,64):
            bad=fixture(off)
            with self.assertRaises(ValueError): inspect_bytes(bad,len(bad))

    def test_ambiguous_or_unsupported_tensor(self):
        for args in ({"second_name":"a"},{"second_kind":999},{"second_kind":12,"second_dims":(4,)},
                     {"second_dims":(0,)}):
            b=fixture(**args)
            with self.assertRaises(ValueError): inspect_bytes(b,len(b))
        b=fixture()
        with self.assertRaises(ValueError): inspect_bytes(b[:20],len(b))

    def test_header_only_requires_pin_and_exact_length(self):
        b=fixture();r=inspect_bytes(b,len(b))
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"head";p.write_bytes(b[:r["header_bytes"]])
            with self.assertRaises(ValueError): inspect_file(p)
            with self.assertRaises(ValueError): inspect_file(p,declared_file_size=len(b))
            with self.assertRaises(ValueError): inspect_file(p,declared_file_size=len(b),expected_header_sha256="0"*64)
            ok=inspect_file(p,declared_file_size=len(b),expected_header_sha256=r["header_sha256"])
            self.assertEqual(ok["scope"],"header_only_declared_extent")
            p.write_bytes(b)
            with self.assertRaises(ValueError): inspect_file(p,declared_file_size=len(b),expected_header_sha256=r["header_sha256"])
