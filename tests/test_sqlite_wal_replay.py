import unittest

from examples.sqlite_wal_replay import replay


class SQLiteDeliveryTests(unittest.TestCase):
    def test_committed_rows_can_be_missing_in_byte_identical_main_copy(self):
        result = replay()
        self.assertTrue(result["source_main_hash_unchanged_after_commit"])
        self.assertGreater(result["wal_bytes_after_commit"], 0)
        self.assertEqual(result["main_only_byte_receipt_counts"],
                         {"modified":0,"moved":0,"added":0,"removed":0,"unchanged":1})
        self.assertEqual(result["expected_rows"],3)
        self.assertEqual(result["main_only_integrity"],"ok")
        self.assertEqual(result["main_only_rows"],2)
        self.assertEqual(result["main_only_missing_ids_count"],1)
        self.assertEqual(result["main_only_stale_versions_count"],1)
        self.assertFalse(result["main_only_matches_expected_records"])
        self.assertEqual(result["backup_integrity"],"ok")
        self.assertEqual(result["backup_rows"],3)
        self.assertTrue(result["backup_matches_expected_records"])
