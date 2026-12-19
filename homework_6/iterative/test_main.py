import unittest

from main import mergesort, quicksort


class TestIterativeSorts(unittest.TestCase):
    def test_sorting(self):
        cases = [[], [3], [9, 2, 7, 1, 5], [2, -1, 2, 0, -1], [4] * 100]
        cases += [list(range(2000)), list(range(2000, 0, -1))]
        for sort in (mergesort, quicksort):
            for arr in cases:
                with self.subTest(sort=sort.__name__, size=len(arr)):
                    original = arr[:]
                    self.assertEqual(sort(arr), sorted(original))
                    self.assertEqual(arr, original)


if __name__ == "__main__":
    unittest.main()
