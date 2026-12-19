from heapq import heappush, heapreplace


def kth_largest(nums, k):
    _check_k(nums, k)
    heap = []

    for value in nums:
        if len(heap) < k:
            _push(heap, value)
        elif value > heap[0]:
            heap[0] = value
            _sift_down(heap)

    return heap[0]


def kth_largest_heapq(nums, k):
    _check_k(nums, k)
    heap = []

    for value in nums:
        if len(heap) < k:
            heappush(heap, value)
        elif value > heap[0]:
            heapreplace(heap, value)

    return heap[0]


def _check_k(nums, k):
    if not 1 <= k <= len(nums):
        raise ValueError("k must be between 1 and len(nums)")


def _push(heap, value):
    heap.append(value)
    child = len(heap) - 1

    while child > 0:
        parent = (child - 1) // 2
        if heap[parent] <= heap[child]:
            break

        heap[parent], heap[child] = heap[child], heap[parent]
        child = parent


def _sift_down(heap):
    parent = 0

    while 2 * parent + 1 < len(heap):
        child = 2 * parent + 1
        if child + 1 < len(heap) and heap[child + 1] < heap[child]:
            child += 1

        if heap[parent] <= heap[child]:
            break

        heap[parent], heap[child] = heap[child], heap[parent]
        parent = child
