import json,unittest
from pathlib import Path
from examples.git_export_stage_native import run
class NativeExportStageTests(unittest.TestCase):
    def test_native_and_staged(self):
        self.assertEqual(run(),json.loads((Path(__file__).parent/"git-export-stage-observed.json").read_text()))
if __name__=="__main__":unittest.main()
