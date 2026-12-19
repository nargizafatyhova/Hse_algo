import unittest

from main import connected_components


class TestConnectedComponents(unittest.TestCase):
    def test_components(self):
        graph = {
            "a": ["b", "c"], "b": ["a", "c"], "c": ["a", "b"],
            "d": ["e"], "e": ["d"], "f": [],
        }
        result = connected_components(graph)
        self.assertCountEqual([set(group) for group in result], [
            {"a", "b", "c"}, {"d", "e"}, {"f"},
        ])
        self.assertEqual(sum(map(len, result)), len(graph))

    def test_empty_and_isolated(self):
        self.assertEqual(connected_components({}), [])
        self.assertEqual(connected_components({1: [], 2: []}), [[1], [2]])

    def test_loops_repeated_edges_and_missing_keys(self):
        graph = {1: [], 2: [1, 2, 3, 3], 4: []}
        result = connected_components(graph)
        self.assertCountEqual([set(group) for group in result], [{1, 2, 3}, {4}])
        self.assertEqual(sum(map(len, result)), 4)

    def test_long_chain(self):
        graph = {i: [i + 1] for i in range(2000)}
        self.assertEqual(connected_components(graph), [list(range(2001))])


if __name__ == "__main__":
    unittest.main()
