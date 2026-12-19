import unittest

from main import cycle_or_topological_sort


class TestDAG(unittest.TestCase):
    def test_topological_order(self):
        graph = {1: [2, 3, 3], 2: [4], 3: [4], 5: [6], 7: []}
        kind, order = cycle_or_topological_sort(graph)
        self.assertEqual(kind, "order")
        self.assertCountEqual(order, range(1, 8))
        positions = {vertex: i for i, vertex in enumerate(order)}
        for vertex, neighbors in graph.items():
            for other in neighbors:
                self.assertLess(positions[vertex], positions[other])

    def test_cycle_in_separate_component(self):
        graph = {"a": ["b"], "c": ["d"], "d": ["e"], "e": ["d"]}
        self.assertEqual(cycle_or_topological_sort(graph), ("cycle", ["d", "e", "d"]))

    def test_self_loop(self):
        self.assertEqual(cycle_or_topological_sort({1: [1]}), ("cycle", [1, 1]))

    def test_empty_graph(self):
        self.assertEqual(cycle_or_topological_sort({}), ("order", []))

    def test_long_chain(self):
        graph = {i: [i + 1] for i in range(2000)}
        self.assertEqual(cycle_or_topological_sort(graph), ("order", list(range(2001))))


if __name__ == "__main__":
    unittest.main()
