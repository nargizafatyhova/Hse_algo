from random import Random
from statistics import median
from time import perf_counter

from homework_6.compare.main import mergesort
from homework_7.heapsort.main import heapsort
from homework_7.makeheap.main import makeheap, makeheap_n_log_n


def measure(func, values):
    samples = []

    for _ in range(5):
        arr = values[:]
        start = perf_counter()
        func(arr)
        samples.append(perf_counter() - start)

    return median(samples) * 1000


if __name__ == "__main__":
    rng = Random(42)
    for n in (10_000, 50_000):
        cases = {
            "descending": list(range(n, 0, -1)),
            "random": rng.sample(range(n), n),
        }
        for name, values in cases.items():
            print(f"{n}, {name}")
            for func in (makeheap_n_log_n, makeheap, heapsort, mergesort, sorted):
                print(f"  {func.__name__:20} {measure(func, values):7.2f} ms")
