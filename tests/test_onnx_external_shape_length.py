import importlib.util
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

from examples.onnx_external_range_review import shape_length_report


@unittest.skipUnless(importlib.util.find_spec("onnx") and importlib.util.find_spec("numpy"),
                     "optional ONNX and NumPy")
class ShapeLengthTests(unittest.TestCase):
    def test_native_metadata_only_shape_and_declared_length(self):
        import numpy as np
        import onnx
        from onnx import helper,numpy_helper,TensorProto,external_data_helper
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for length in (4,7,8,9,12,0,None):
                w=numpy_helper.from_array(np.array([1,2],dtype=np.float32),name="W")
                external_data_helper.set_external_data(w,location="weights.bin",offset=8,length=length)
                w.ClearField("raw_data")
                graph=helper.make_graph([helper.make_node("Add",["X","W"],["Y"])],"fixture",
                    [helper.make_tensor_value_info("X",TensorProto.FLOAT,[2])],
                    [helper.make_tensor_value_info("Y",TensorProto.FLOAT,[2])],[w])
                model=helper.make_model(graph,opset_imports=[helper.make_opsetid("",18)],ir_version=10)
                d=root/str(length);d.mkdir();p=d/"model.onnx";p.write_bytes(model.SerializeToString())
                # No weight file exists during the metadata-only gate.
                if length in (0,None):
                    with self.assertRaises(ValueError):shape_length_report(p)
                else:
                    r=shape_length_report(p)
                    self.assertFalse(r["external_files_read"])
                    self.assertEqual(r["matches"],length==8)
                    self.assertEqual(r["ranges"]["W"]["expected_length"],8)
                proc=subprocess.run([sys.executable,"-m","examples.onnx_external_range_review",
                    str(p),"--shape-only"],capture_output=True)
                self.assertEqual(proc.returncode,2 if length in (0,None) else int(length!=8),proc.stderr)
                if length not in (0,None):
                    self.assertEqual(json.loads(proc.stdout)["ranges"]["W"]["declared_length"],length)
                self.assertFalse((d/"weights.bin").exists())
                # With real data present, even wrong declared lengths pass
                # the checker/load fixture; materialization/runtime are separate.
                (d/"weights.bin").write_bytes(b"HEAD0000"+struct.pack("<fff",1,2,3)+b"TAIL")
                onnx.checker.check_model(str(p))
                loaded=onnx.load(str(p))
                if length==8:
                    self.assertEqual(numpy_helper.to_array(loaded.graph.initializer[0]).tolist(),[1,2])
                else:
                    with self.assertRaises(ValueError):
                        numpy_helper.to_array(loaded.graph.initializer[0])

    def test_fixed_width_metadata_controls(self):
        import onnx
        from onnx import helper, TensorProto
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"metadata.onnx"
            for dtype,dims,length,expected in (
                (TensorProto.FLOAT16,[2,3],12,12),
                (TensorProto.FLOAT16,[400_000_000],800_000_000,800_000_000),
                (TensorProto.INT64,[],8,8),
                (TensorProto.UINT8,[3,4],11,12),
                (TensorProto.INT4,[3],2,None),
                (TensorProto.FLOAT,[0],1,None),
                (TensorProto.FLOAT,[-1],4,None),
            ):
                tensor=TensorProto(name="W",data_type=dtype,dims=dims,data_location=TensorProto.EXTERNAL)
                for k,v in (("location","weights.bin"),("offset","0"),("length",str(length))):
                    entry=tensor.external_data.add();entry.key=k;entry.value=v
                graph=helper.make_graph([],"metadata",[],[],[tensor])
                model=helper.make_model(graph)
                p.write_bytes(model.SerializeToString())
                if expected is None:
                    with self.assertRaises(ValueError):shape_length_report(p)
                else:
                    report=shape_length_report(p)
                    self.assertEqual(report["ranges"]["W"]["expected_length"],expected)
                    self.assertEqual(report["matches"],length==expected)
                    self.assertEqual(report["locations"],{"weights.bin":{"range_count":1,"declared_bytes_sum":length,"max_end":length}})
                self.assertFalse((p.parent/"weights.bin").exists())

    def test_inline_tensor_attributes_not_external_payloads(self):
        import onnx
        from onnx import helper,TensorProto
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"metadata.onnx"
            tensor=TensorProto(name="W",data_type=TensorProto.FLOAT,dims=[2],data_location=TensorProto.EXTERNAL)
            for k,v in (("location","weights.bin"),("offset","0"),("length","8")):
                entry=tensor.external_data.add();entry.key=k;entry.value=v
            inline=helper.make_tensor("constant",TensorProto.FLOAT,[1],[1.0])
            node=helper.make_node("Constant",[],["c"],value=inline)
            graph=helper.make_graph([node],"metadata",[],[],[tensor])
            model=helper.make_model(graph);p.write_bytes(model.SerializeToString())
            self.assertTrue(shape_length_report(p)["matches"])
            model.graph.node[0].attribute[0].t.CopyFrom(tensor)
            p.write_bytes(model.SerializeToString())
            with self.assertRaisesRegex(ValueError,"external tensor attribute"):
                shape_length_report(p)

    def test_public_summary_requires_exact_pinned_metadata(self):
        from examples.public_onnx_graph_replay import location,summarize
        expected={"weights.bin":location(1,8),"weights.bin_1":location(2,12)}
        spec={"repo":"fixture","revision":"pinned","variant":"fixture",
              "graph_sha256":"abc","graph_bytes":100,"locations":expected}
        receipt={"graph_sha256":"abc","matches":True,"external_files_read":False,
                 "ranges":{"W":{},"V":{},"B":{}},"locations":expected}
        self.assertEqual(summarize(spec,receipt)["advertised_external_bytes"],20)
        for patch in ({"graph_sha256":"wrong"},{"external_files_read":True},
                      {"matches":False},{"ranges":{}},
                      {"locations":{"weights.bin":location(3,20)}},
                      {"locations":{"weights.bin":location(1,9),"weights.bin_1":location(2,11)}}):
            with self.assertRaises(ValueError):
                summarize(spec,{**receipt,**patch})

    @unittest.skipUnless(importlib.util.find_spec("onnxruntime"), "optional ONNX Runtime")
    def test_native_runtime_fixed_width_length_boundary(self):
        import onnx
        import onnxruntime as ort
        import numpy as np
        from onnx import helper,numpy_helper,TensorProto,external_data_helper
        from onnxruntime.capi.onnxruntime_pybind11_state import RuntimeException
        opts=ort.SessionOptions();opts.intra_op_num_threads=1;opts.inter_op_num_threads=1;opts.log_severity_level=4
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for length in (4,7,8,9,12,0,None):
                w=numpy_helper.from_array(np.array([1,2],dtype=np.float32),name="W")
                external_data_helper.set_external_data(w,location="weights.bin",offset=8,length=length)
                w.ClearField("raw_data")
                graph=helper.make_graph([helper.make_node("Add",["X","W"],["Y"])],"fixture",
                    [helper.make_tensor_value_info("X",TensorProto.FLOAT,[2])],
                    [helper.make_tensor_value_info("Y",TensorProto.FLOAT,[2])],[w])
                model=helper.make_model(graph,opset_imports=[helper.make_opsetid("",18)],ir_version=10)
                p=root/"model.onnx";p.write_bytes(model.SerializeToString())
                (root/"weights.bin").write_bytes(b"HEAD0000"+struct.pack("<fff",1,2,3)+b"TAIL")
                if length in (8,0,None):
                    session=ort.InferenceSession(str(p),opts,providers=["CPUExecutionProvider"])
                    self.assertEqual(session.run(None,{"X":np.array([10,20],dtype=np.float32)})[0].tolist(),[11,22])
                else:
                    with self.assertRaises(RuntimeException):
                        ort.InferenceSession(str(p),opts,providers=["CPUExecutionProvider"])
