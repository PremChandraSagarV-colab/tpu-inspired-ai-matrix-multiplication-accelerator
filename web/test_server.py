import unittest

from server import InputError, simulate, signed_word


class SystolicModelTests(unittest.TestCase):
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
            simulate([[1, 2], [3, 4]], [[1, 2], [3, 4]])
        with self.assertRaises(InputError):
            simulate([[1] * 4 for _ in range(4)], [[1] * 3 for _ in range(4)])
        with self.assertRaises(InputError):
            simulate([[32768] * 4 for _ in range(4)], [[1] * 4 for _ in range(4)])


if __name__ == "__main__":
    unittest.main()
