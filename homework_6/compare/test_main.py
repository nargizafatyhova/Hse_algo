import unittest

from main import mergesort, quicksort, timer


class TestCompare(unittest.TestCase):
    def test_sorting(self):
        cases = [[], [3], [3, -2, 0, 3, -2], list(range(60, -1, -1)), [7] * 100]
        for sort in (mergesort, quicksort):
            for arr in cases:
                with self.subTest(sort=sort.__name__, arr=arr):
                    original = arr[:]
                    self.assertEqual(sort(arr), sorted(original))
                    self.assertEqual(arr, original)

    def test_timer(self):
        @timer
        def add(a, b):
            return a + b

        result, seconds = add(4, b=2)
        self.assertEqual(result, 6)
        self.assertGreaterEqual(seconds, 0)
        self.assertEqual(add.__name__, "add")


if __name__ == "__main__":
    unittest.main()
