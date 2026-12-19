import unittest

from main import makeheap, makeheap_n_log_n


class TestMakeheap(unittest.TestCase):
    def test_build(self):
        cases = [[], [3], [2, 1], [4, -1, 0, -1, 2], list(range(100, 0, -1))]
        for build in (makeheap, makeheap_n_log_n):
            for values in cases:
                with self.subTest(build=build.__name__, size=len(values)):
                    arr = values[:]
                    self.assertIs(build(arr), arr)
                    self.assertCountEqual(arr, values)
                    for child in range(1, len(arr)):
                        self.assertLessEqual(arr[(child - 1) // 2], arr[child])


if __name__ == "__main__":
    unittest.main()
