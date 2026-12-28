import unittest
from examples.onnx_kernel_dtype_review import review, unique_pairs


def event(dtype="float16", provider="CPUExecutionProvider", op="GroupQueryAttention"):
    return {"cat": "Node", "name": "node_kernel_time",
            "args": {"op_name": op, "provider": provider,
                     "input_type_shape": [{dtype: [1, 2, 64]}]}}


class KernelReceiptTests(unittest.TestCase):
    def check(self, events, count=1):
        return review(events, operator="GroupQueryAttention", dtype="float16", count=count)

    def test_exact_declared_count_and_provider(self):
        self.assertTrue(self.check([event()])["matched"])
        self.assertTrue(self.check([event(), event()], 2)["matched"])
        for events in ([], [event(), event()], [event("float")],
                       [event(provider="CUDAExecutionProvider")]):
            self.assertFalse(self.check(events)["matched"])

    def test_selection_and_invalid_event(self):
        self.assertTrue(self.check([event(op="Cast"), event()])["matched"])
        invalid = event()
        invalid["args"]["input_type_shape"] = [{"float16": [1], "float": [1]}]
        with self.assertRaises(ValueError):
            self.check([invalid])
        with self.assertRaises(ValueError):
            self.check([{"cat": "Node", "name": "node_kernel_time", "args": {}}])
        with self.assertRaises(ValueError):
            self.check([event()], 0)

    def test_duplicate_json_member(self):
        with self.assertRaises(ValueError):
            unique_pairs([("dtype", "float16"), ("dtype", "float")])
