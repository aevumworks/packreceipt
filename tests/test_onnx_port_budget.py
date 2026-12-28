import unittest
from examples.onnx_port_budget import calculate
class BudgetTests(unittest.TestCase):
    def test_explicit_logical_byte_count_and_limit(self):
        interface={"inputs":[{"name":"cache","dtype":"FLOAT16","shape":[{"symbol":"batch"},8,{"symbol":"past"},64],"initializer_default":False}],"outputs":[]}
        selected=[{"role":"inputs","name":"cache"}]
        r=calculate(interface,selected,{"batch":1,"past":4096},4194304)
        self.assertEqual(r["logical_bytes"],4194304);self.assertTrue(r["matches"]);self.assertFalse(r["runtime_memory_measured"])
        self.assertFalse(calculate(interface,selected,{"batch":1,"past":4096},4194303)["matches"])
        self.assertEqual(calculate(interface,selected,{"batch":1,"past":0},0)["logical_bytes"],0)
    def test_no_guessing_unknown_symbols_or_duplicates(self):
        interface={"inputs":[{"name":"cache","dtype":"FLOAT","shape":[{"symbol":"past + 1"}],"initializer_default":False}],"outputs":[]}
        selected=[{"role":"inputs","name":"cache"}]
        for symbols in [{"past":3},{"past + 1":4,"typo":5}]:
            with self.assertRaises(ValueError):calculate(interface,selected,symbols,100)
        self.assertEqual(calculate(interface,selected,{"past + 1":4},16)["logical_bytes"],16)
        with self.assertRaises(ValueError):calculate(interface,selected*2,{"past + 1":4},100)
