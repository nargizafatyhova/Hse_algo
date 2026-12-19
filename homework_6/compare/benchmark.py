from random import Random
from statistics import median

from main import mergesort, quicksort, timer


if __name__ == "__main__":
    n = 30_000
    rng = Random(42)
    cases = {"equal": [7] * n, "random": rng.sample(range(n), n)}

    for name, arr in cases.items():
        for sort in (mergesort, quicksort):
            timed_sort = timer(sort)
            samples = [timed_sort(arr)[1] for _ in range(5)]
            print(f"{name}, {sort.__name__}: {median(samples) * 1000:.2f} ms")
