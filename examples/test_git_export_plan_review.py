import json,unittest
from pathlib import Path
from examples.git_export_plan_native import run
class ExportPlanTests(unittest.TestCase):
    def test_actual_git_replay(self):
        expected=json.loads((Path(__file__).parent/"git-export-plan-observed.json").read_text())
        self.assertEqual(run(),expected)
if __name__=="__main__":unittest.main()
