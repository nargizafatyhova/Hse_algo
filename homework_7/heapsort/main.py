def heapsort(arr):
    def sift_down(parent, end):
        while 2 * parent + 1 < end:
            child = 2 * parent + 1
            if child + 1 < end and arr[child] < arr[child + 1]:
                child += 1

            if arr[child] <= arr[parent]:
                break

            arr[parent], arr[child] = arr[child], arr[parent]
            parent = child

    for i in range(len(arr) // 2 - 1, -1, -1):
        sift_down(i, len(arr))

    for end in range(len(arr) - 1, 0, -1):
        arr[0], arr[end] = arr[end], arr[0]
        sift_down(0, end)

    return arr
