from random import randrange


def kth_largest(nums, k):
    if not 1 <= k <= len(nums):
        raise ValueError("k must be between 1 and len(nums)")

    arr = list(nums)
    target = len(arr) - k
    left, right = 0, len(arr) - 1

    while True:
        pivot = arr[randrange(left, right + 1)]
        low, i, high = left, left, right

        while i <= high:
            if arr[i] < pivot:
                arr[low], arr[i] = arr[i], arr[low]
                low += 1
                i += 1
            elif pivot < arr[i]:
                arr[high], arr[i] = arr[i], arr[high]
                high -= 1
            else:
                i += 1

        if target < low:
            right = low - 1
        elif target > high:
            left = high + 1
        else:
            return pivot
