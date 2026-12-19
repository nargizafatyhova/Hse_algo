import unittest

from main import heapsort


class TestHeapsort(unittest.TestCase):
    def test_sorting_in_place(self):
        cases = [[], [4], [2, 1], [-3, 0, -3, 5, 1], [2] * 50]
        cases += [list(range(100)), list(range(100, 0, -1))]
        for arr in cases:
            with self.subTest(size=len(arr)):
                expected = sorted(arr)
                self.assertIs(heapsort(arr), arr)
                self.assertEqual(arr, expected)


if __name__ == "__main__":
    unittest.main()
