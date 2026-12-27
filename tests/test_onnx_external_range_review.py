import importlib.util
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

from examples.onnx_external_range_review import compare


@unittest.skipUnless(importlib.util.find_spec("onnx") and importlib.util.find_spec("numpy"),
                     "optional ONNX and NumPy")
class ExternalRangeTests(unittest.TestCase):
    def test_native_graph_and_range_receipt(self):
        import numpy as np
        import onnx
        from onnx import helper,numpy_helper,TensorProto,external_data_helper
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            w=numpy_helper.from_array(np.array([1,2],dtype=np.float32),name="W")
            external_data_helper.set_external_data(w,location="weights.bin",offset=8,length=8)
            w.ClearField("raw_data")
            graph=helper.make_graph([helper.make_node("Add",["X","W"],["Y"])],"fixture",
                [helper.make_tensor_value_info("X",TensorProto.FLOAT,[2])],
                [helper.make_tensor_value_info("Y",TensorProto.FLOAT,[2])],[w])
            model=helper.make_model(graph,opset_imports=[helper.make_opsetid("",18)],ir_version=10)
            blob=model.SerializeToString()
            weights=b"HEAD0000"+struct.pack("<ff",1,2)+b"TAIL0000"
            fixtures={
                "approved":(weights,"match"),
                "padding":(b"HEAD0001"+weights[8:],"match"),
                "active":(weights[:8]+struct.pack("<ff",4,5)+weights[16:],"different"),
                "truncated":(weights[:14],"truncated"),
                "missing":(None,"missing"),
            }
            for name,(data,_) in fixtures.items():
                d=root/name;d.mkdir();(d/"model.onnx").write_bytes(blob)
                if data is not None:(d/"weights.bin").write_bytes(data)
            approved=root/"approved/model.onnx"
            for name,(_,status) in fixtures.items():
                path=root/name/"model.onnx"
                receipt=compare(approved,path)
                self.assertTrue(receipt["graph_matches"])
                self.assertEqual(receipt["ranges"]["W"]["status"],status)
                self.assertEqual(receipt["matches"],status=="match")
                self.assertEqual(onnx.load(str(path),load_external_data=False).SerializeToString(),blob)
                if name=="missing":
                    with self.assertRaises(onnx.checker.ValidationError):
                        onnx.checker.check_model(str(path))
                else:
                    # The real checker accepts even the shortened range in
                    # this pinned native fixture; it is not an exact-byte gate.
                    onnx.checker.check_model(str(path))
                    onnx.load(str(path))
            cli=subprocess.run([sys.executable,"-m","examples.onnx_external_range_review",
                str(approved),str(root/"truncated/model.onnx")],capture_output=True)
            self.assertEqual(cli.returncode,1,cli.stderr)
            self.assertEqual(json.loads(cli.stdout)["ranges"]["W"]["status"],"truncated")
            # Approving a missing external source is unavailable, not a match.
            with self.assertRaises(ValueError):
                compare(root/"missing/model.onnx",approved)
            model.graph.name="different"
            changed=root/"changed.onnx";changed.write_bytes(model.SerializeToString())
            self.assertFalse(compare(approved,changed)["graph_matches"])
            # Explicit range syntax cannot silently fall back.
            field=next(v for v in model.graph.initializer[0].external_data if v.key=="location")
            field.value="folder/weights.bin"
            changed.write_bytes(model.SerializeToString())
            with self.assertRaises(ValueError):compare(changed,changed)

    @unittest.skipUnless(importlib.util.find_spec("onnxruntime"), "optional ONNX Runtime")
    def test_native_runtime_same_graph_different_range(self):
        import numpy as np
        import onnx
        import onnxruntime as ort
        from onnxruntime.capi.onnxruntime_pybind11_state import RuntimeException
        from onnx import helper,numpy_helper,TensorProto,external_data_helper
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            w=numpy_helper.from_array(np.array([1,2],dtype=np.float32),name="W")
            external_data_helper.set_external_data(w,location="weights.bin",offset=8,length=8)
            w.ClearField("raw_data")
            graph=helper.make_graph([helper.make_node("Add",["X","W"],["Y"])],"fixture",
                [helper.make_tensor_value_info("X",TensorProto.FLOAT,[2])],
                [helper.make_tensor_value_info("Y",TensorProto.FLOAT,[2])],[w])
            blob=helper.make_model(graph,opset_imports=[helper.make_opsetid("",18)],ir_version=10).SerializeToString()
            opts=ort.SessionOptions();opts.intra_op_num_threads=1;opts.inter_op_num_threads=1;opts.log_severity_level=4
            for name,data,expected in (
                ("approved",b"HEAD0000"+struct.pack("<ff",1,2)+b"TAIL0000",[11,22]),
                ("padding",b"HEAD0001"+struct.pack("<ff",1,2)+b"TAIL0000",[11,22]),
                ("active",b"HEAD0000"+struct.pack("<ff",4,5)+b"TAIL0000",[14,25]),
                ("truncated",b"HEAD0000"+struct.pack("<ff",1,2)[:6],None),
                ("missing",None,None),
            ):
                d=root/name;d.mkdir();path=d/"model.onnx";path.write_bytes(blob)
                if data is not None:(d/"weights.bin").write_bytes(data)
                if expected is None:
                    with self.assertRaises(RuntimeException):
                        ort.InferenceSession(str(path),opts,providers=["CPUExecutionProvider"])
                else:
                    session=ort.InferenceSession(str(path),opts,providers=["CPUExecutionProvider"])
                    result=session.run(None,{"X":np.array([10,20],dtype=np.float32)})
                    self.assertEqual(result[0].tolist(),expected)
