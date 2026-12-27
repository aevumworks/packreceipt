from pathlib import Path
import json
import unittest

from examples.zip_manifest_review import check_extra_fields
from examples.zip_unicode_name_replay import replay
from packreceipt.core import ReceiptError


class ZipUnicodePolicyTests(unittest.TestCase):
    def test_actual_alternate_names_rejected_consistently(self):
        rows=replay()["rows"]
        self.assertEqual(len(rows),7)
        for key in ("unicode_extra","local_only","central_only","same_alternate"):
            self.assertEqual({r["exit"] for r in rows[key]["review"].values()},{2})
            self.assertTrue(rows[key]["crc_payload_ok"])
        self.assertEqual(rows["utf8_with_timestamp"]["review"]["unicode"]["exit"],0)

    def test_malformed_or_alternate_extra_rejected(self):
        for extra in (b"\x55",bytes.fromhex("5554050001"),bytes.fromhex("75700000")):
            with self.assertRaises(ReceiptError):check_extra_fields(extra)
        check_extra_fields(bytes.fromhex("555405000100000000"))
