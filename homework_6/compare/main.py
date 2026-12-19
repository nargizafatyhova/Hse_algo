from functools import wraps
from time import perf_counter


def timer(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        start = perf_counter()
        result = func(*args, **kwargs)
        return result, perf_counter() - start

    return wrapper


def mergesort(arr):
    if len(arr) <= 1:
        return list(arr)

    mid = len(arr) // 2
    left = mergesort(arr[:mid])
    right = mergesort(arr[mid:])
    result = []
    i = j = 0

    while i < len(left) and j < len(right):
        if right[j] < left[i]:
            result.append(right[j])
            j += 1
        else:
            result.append(left[i])
            i += 1

    result.extend(left[i:])
    result.extend(right[j:])
    return result


def quicksort(arr):
    if len(arr) <= 1:
        return list(arr)

    pivot = arr[len(arr) // 2]
    left, equal, right = [], [], []

    for value in arr:
        if value < pivot:
            left.append(value)
        elif pivot < value:
            right.append(value)
        else:
            equal.append(value)

    return quicksort(left) + equal + quicksort(right)
