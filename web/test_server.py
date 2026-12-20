import unittest
import xml.etree.ElementTree as ET
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from server import InputError, find_logisim, logisim_2x2_package, logisim_image, logisim_package, logisim_test_vector, simulate, signed_word, verify_logisim_2x2


class SystolicModelTests(unittest.TestCase):
    def test_two_by_two_example_and_cycle_schedule(self):
        run = simulate([[1, 2], [3, 4]], [[5, 6], [7, 8]])
        self.assertEqual(run["result"], [[19, 22], [43, 50]])
        self.assertEqual((run["tileSize"], run["wordBits"], run["cycles"], run["macCount"]), (2, 9, 4, 8))
        self.assertEqual([len(c["events"]) for c in run["timeline"][0]["cycles"]], [1, 3, 3, 1])
        self.assertIn("combinational", run["mode"])

    def test_two_by_two_logisim_package_has_lane_values(self):
        with ZipFile(BytesIO(logisim_2x2_package([[1, 2], [3, 4]], [[5, 6], [7, 8]]))) as bundle:
            self.assertIn("TPU_2x2_Parallel_MAC_Baseline.circ", bundle.namelist())
            self.assertIn("logisim_test_vector.txt", bundle.namelist())
            self.assertIn(b"19 22 43 50", bundle.read("logisim_test_vector.txt"))
            lane_values = bundle.read("lane_values.csv").decode()
            self.assertIn("C11,1,5,2,7,19", lane_values)
            self.assertIn("C12,1,6,2,8,22", lane_values)
            self.assertIn("C21,3,5,4,7,43", lane_values)
            self.assertIn("C22,3,6,4,8,50", lane_values)

    def test_logisim_operand_pins_are_four_bit_and_zero_extended(self):
        circuit_path = Path(__file__).resolve().parent.parent / "TPU_2x2_Parallel_MAC_Baseline.circ"
        root = ET.parse(circuit_path).getroot()
        circuit = next(c for c in root.findall("circuit") if c.get("name") == "main")
        pins = [c for c in circuit.findall("comp") if c.get("name") == "Pin"]
        widths = {
            next(a.get("val") for a in pin.findall("a") if a.get("name") == "label"):
            next(a.get("val") for a in pin.findall("a") if a.get("name") == "width")
            for pin in pins
        }
        operands = [name for name in widths if "_" in name]
        outputs = [name for name in ("C11", "C12", "C21", "C22") if name in widths]
        self.assertEqual(len(operands), 16)
        self.assertTrue(all(widths[name] == "4" for name in operands))
        self.assertTrue(all(widths[name] == "9" for name in outputs))
        self.assertEqual(sum(c.get("name") == "Bit Extender" for c in circuit.findall("comp")), 16)

    def test_native_logisim_vector_orders_lanes_and_expected_outputs(self):
        vector, result = logisim_test_vector([[1, 2], [3, 4]], [[5, 6], [7, 8]])
        self.assertEqual(result, [[19, 22], [43, 50]])
        self.assertIn("C11_A11[4] C11_B11[4]", vector)
        self.assertIn("1 5 2 7 1 6 2 8 3 5 4 7 3 6 4 8 19 22 43 50", vector)

    @unittest.skipUnless(find_logisim(), "Logisim Evolution is not installed")
    def test_actual_logisim_circuit_passes_demo_vector(self):
        run = verify_logisim_2x2([[1, 2], [3, 4]], [[5, 6], [7, 8]])
        self.assertTrue(run["passed"], run["report"])
        self.assertEqual(run["result"], [[19, 22], [43, 50]])
        self.assertIn("Passed: 1, Failed: 0", run["report"])
        max_width = verify_logisim_2x2([[15, 15], [15, 15]], [[15, 15], [15, 15]])
        self.assertTrue(max_width["passed"], max_width["report"])
        self.assertEqual(max_width["result"], [[450, 450], [450, 450]])

    def test_four_by_four_wavefront_and_known_product(self):
        a = [[1, 2, 3, 4], [2, 0, 1, 3], [3, 1, 2, 0], [1, 1, 1, 1]]
        b = [[2, 1, 0, 3], [1, 2, 3, 0], [0, 1, 2, 1], [3, 0, 1, 2]]
        run = simulate(a, b)
        self.assertEqual(run["result"], [[16, 8, 16, 14], [13, 3, 5, 13], [7, 7, 7, 11], [6, 4, 6, 6]])
        self.assertEqual((run["cycles"], run["macCount"], run["tileCount"]), (10, 64, 1))
        self.assertEqual([len(c["events"]) for c in run["timeline"][0]["cycles"]], [1, 3, 6, 10, 12, 12, 10, 6, 3, 1])

    def test_larger_sizes_reuse_the_tile_and_match_reference(self):
        for size, tiles, cycles in ((8, 8, 80), (12, 27, 270)):
            with self.subTest(size=size):
                a = [[(r + c) % 5 - 2 for c in range(size)] for r in range(size)]
                b = [[(r * 2 - c) % 7 - 3 for c in range(size)] for r in range(size)]
                run = simulate(a, b)
                reference = [[sum(a[r][k] * b[k][c] for k in range(size)) for c in range(size)] for r in range(size)]
                self.assertEqual(run["result"], reference)
                self.assertEqual((run["tileCount"], run["cycles"], run["macCount"]), (tiles, cycles, size ** 3))

    def test_accumulator_wraps_as_signed_sixteen_bit(self):
        run = simulate([[32767] * 4 for _ in range(4)], [[1] * 4 for _ in range(4)])
        self.assertEqual(run["result"][0][0], -4)
        self.assertTrue(run["overflowPossible"])
        self.assertEqual(signed_word(32768), -32768)

    def test_rejects_unsupported_or_malformed_data(self):
        with self.assertRaises(InputError):
            simulate([[1] * 3 for _ in range(3)], [[1] * 3 for _ in range(3)])
        with self.assertRaises(InputError):
            simulate([[1] * 4 for _ in range(4)], [[1] * 3 for _ in range(4)])
        with self.assertRaises(InputError):
            simulate([[32768] * 4 for _ in range(4)], [[1] * 4 for _ in range(4)])

    def test_logisim_export_encodes_signed_words_and_program(self):
        a = [[-1, 2, 3, 4], [5, 6, 7, 8], [9, 10, 11, 12], [13, 14, 15, 16]]
        b = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
        self.assertEqual(
            logisim_image(a),
            "v2.0 raw\nFFFF 0002 0003 0004 0005 0006 0007 0008 0009 000A 000B 000C 000D 000E 000F 0010\n",
        )
        with ZipFile(BytesIO(logisim_package(a, b))) as bundle:
            self.assertEqual(bundle.namelist(), ["RAM_A.hex", "RAM_B.hex", "INSTRUCTION_RAM.hex", "LOAD_IN_LOGISIM.txt"])
            self.assertEqual(bundle.read("RAM_A.hex").decode(), logisim_image(a))
            self.assertEqual(bundle.read("INSTRUCTION_RAM.hex").decode(), "v2.0 raw\n1000 2000 3000 4000\n")
            self.assertIn(b"Load Image", bundle.read("LOAD_IN_LOGISIM.txt"))
        with self.assertRaises(InputError):
            logisim_image([[0] * 3 for _ in range(4)])
        with self.assertRaises(InputError):
            simulate([[16, 0], [0, 0]], [[1, 0], [0, 1]])


if __name__ == "__main__":
    unittest.main()
