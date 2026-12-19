import unittest

from main import dijkstra


class TestDijkstra(unittest.TestCase):
    def test_shorter_path_and_unreachable_vertex(self):
        graph = {
            "a": [("b", 6), ("c", 2)], "b": [("d", 3)],
            "c": [("b", 1), ("d", 8)], "e": [],
        }
        self.assertEqual(dijkstra(graph, "a"), {
            "a": 0, "b": 3, "c": 2, "d": 6, "e": float("inf"),
        })

    def test_parallel_edges_zero_weights_and_ties(self):
        graph = {"a": [(1, 5), (1, 0), ("b", 0)], 1: [("a", 0)], "b": [("b", 0)]}
        self.assertEqual(dijkstra(graph, "a"), {"a": 0, 1: 0, "b": 0})

    def test_isolated_start(self):
        self.assertEqual(dijkstra({1: []}, 1), {1: 0})

    def test_start_only_in_neighbors(self):
        self.assertEqual(dijkstra({1: [(2, 7)]}, 2), {1: float("inf"), 2: 0})

    def test_missing_start(self):
        with self.assertRaises(ValueError):
            dijkstra({}, "a")

    def test_negative_weight(self):
        with self.assertRaises(ValueError):
            dijkstra({1: [(2, -1)], 3: []}, 3)


if __name__ == "__main__":
    unittest.main()
