import unittest
import xml.etree.ElementTree as ET
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from server import InputError, clocked_logisim_test_vector, find_clocked_logisim_runner, find_logisim, logisim_2x2_package, logisim_image, logisim_package, logisim_test_vector, simulate, signed_word, verify_logisim_2x2


class SystolicModelTests(unittest.TestCase):
    def test_two_by_two_example_and_cycle_schedule(self):
        run = simulate([[1, 2], [3, 4]], [[5, 6], [7, 8]])
        self.assertEqual(run["result"], [[19, 22], [43, 50]])
        self.assertEqual((run["tileSize"], run["wordBits"], run["cycles"], run["macCount"]), (2, 16, 4, 8))
        self.assertEqual([len(c["events"]) for c in run["timeline"][0]["cycles"]], [1, 3, 3, 1])
        self.assertIn("clocked", run["mode"])

    def test_two_by_two_logisim_package_has_lane_values(self):
        with ZipFile(BytesIO(logisim_2x2_package([[1, 2], [3, 4]], [[5, 6], [7, 8]]))) as bundle:
            self.assertIn("TPU_2x2_Clocked_Systolic.circ", bundle.namelist())
            self.assertIn("clocked_2x2_test_vector.txt", bundle.namelist())
            self.assertIn(b"19 22 43 50", bundle.read("clocked_2x2_test_vector.txt"))
            self.assertIn(b"Clocked 2x2 systolic PE mesh", bundle.read("RUN_CLOCKED_2x2.txt"))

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

    def test_clocked_wavefront_vector_skews_inputs_and_drains_all_outputs(self):
        vector, result = clocked_logisim_test_vector([[1, 2], [3, 4]], [[5, 6], [7, 8]])
        self.assertEqual(result, [[19, 22], [43, 50]])
        self.assertIn("A1[16] A2[16] B1[16] B2[16]", vector)
        self.assertIn("CLK11[1] CLK12[1] CLK21[1] CLK22[1]", vector)
        self.assertIn("19 22 43 50", vector)
        self.assertEqual(len([line for line in vector.splitlines() if line and not line.startswith("#")][-1].split()), 18)
        saved = Path(__file__).resolve().parent.parent / "clocked_2x2_test_vector.txt"
        self.assertEqual(saved.read_text(encoding="ascii"), vector)

    def test_clocked_circuit_contains_four_registered_mac_lanes(self):
        circuit_path = Path(__file__).resolve().parent.parent / "TPU_2x2_Clocked_Systolic.circ"
        root = ET.parse(circuit_path).getroot()
        circuit = next(c for c in root.findall("circuit") if c.get("name") == "SYSTOLIC2X2_CLOCKED")
        labels = {
            next((a.get("val") for a in comp.findall("a") if a.get("name") == "label"), None)
            for comp in circuit.findall("comp") if comp.get("name") == "Pin"
        }
        self.assertTrue({"A1", "A2", "B1", "B2", "C11", "C12", "C21", "C22"}.issubset(labels))
        self.assertTrue({f"CLK{r}{c}" for r in (1, 2) for c in (1, 2)}.issubset(labels))
        self.assertEqual(sum(comp.get("name") == "Multiplier" for comp in circuit.findall("comp")), 4)
        self.assertEqual(sum(comp.get("name") == "Adder" for comp in circuit.findall("comp")), 4)
        self.assertEqual(sum(comp.get("name") == "Register" for comp in circuit.findall("comp")), 12)

    @unittest.skipUnless(find_clocked_logisim_runner(), "Java 21 and Logisim Evolution 5.1 sequential runner are not installed")
    def test_actual_logisim_circuit_passes_demo_vector(self):
        run = verify_logisim_2x2([[1, 2], [3, 4]], [[5, 6], [7, 8]])
        self.assertTrue(run["passed"], run["report"])
        self.assertEqual(run["result"], [[19, 22], [43, 50]])
        self.assertIn("Passed: 8, Failed: 0", run["report"])
        max_width = verify_logisim_2x2([[15, 15], [15, 15]], [[15, 15], [15, 15]])
        self.assertTrue(max_width["passed"], max_width["report"])
        self.assertEqual(max_width["result"], [[450, 450], [450, 450]])
        mixed = verify_logisim_2x2([[0, 3], [15, 2]], [[8, 9], [4, 1]])
        self.assertTrue(mixed["passed"], mixed["report"])
        self.assertEqual(mixed["result"], [[12, 3], [128, 137]])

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
