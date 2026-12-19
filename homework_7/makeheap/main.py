def makeheap_n_log_n(arr):
    for i in range(1, len(arr)):
        child = i

        while child > 0:
            parent = (child - 1) // 2
            if arr[parent] <= arr[child]:
                break

            arr[parent], arr[child] = arr[child], arr[parent]
            child = parent

    return arr


def makeheap(arr):
    for i in range(len(arr) // 2 - 1, -1, -1):
        _sift_down(arr, i)

    return arr


def _sift_down(arr, parent):
    while 2 * parent + 1 < len(arr):
        child = 2 * parent + 1
        if child + 1 < len(arr) and arr[child + 1] < arr[child]:
            child += 1

        if arr[parent] <= arr[child]:
            break

        arr[parent], arr[child] = arr[child], arr[parent]
        parent = child
