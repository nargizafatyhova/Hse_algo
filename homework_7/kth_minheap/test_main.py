import unittest

from main import kth_largest, kth_largest_heapq


class TestKthMinheap(unittest.TestCase):
    def test_examples(self):
        for find in (kth_largest, kth_largest_heapq):
            self.assertEqual(find([3, 2, 1, 5, 6, 4], 2), 5)
            self.assertEqual(find([3, 2, 3, 1, 2, 4, 5, 5, 6], 4), 4)

    def test_every_rank(self):
        for find in (kth_largest, kth_largest_heapq):
            for nums in ([6], [4] * 20, [9, 2, -1, 2, 0, -3]):
                original = nums[:]
                for k, expected in enumerate(sorted(original, reverse=True), 1):
                    self.assertEqual(find(nums, k), expected)
                self.assertEqual(nums, original)

    def test_invalid_k(self):
        for find in (kth_largest, kth_largest_heapq):
            for nums, k in [([], 1), ([1], 0), ([1], 2)]:
                with self.assertRaises(ValueError):
                    find(nums, k)


if __name__ == "__main__":
    unittest.main()
