def mergesort(arr):
    result = list(arr)
    width = 1

    while width < len(result):
        merged = []

        for start in range(0, len(result), 2 * width):
            mid = min(start + width, len(result))
            end = min(start + 2 * width, len(result))
            i, j = start, mid

            while i < mid and j < end:
                if result[j] < result[i]:
                    merged.append(result[j])
                    j += 1
                else:
                    merged.append(result[i])
                    i += 1

            merged.extend(result[i:mid])
            merged.extend(result[j:end])

        result = merged
        width *= 2

    return result


def quicksort(arr):
    result = list(arr)
    stack = [(0, len(result) - 1)]

    while stack:
        left, right = stack.pop()

        while left < right:
            pivot = result[(left + right) // 2]
            low, i, high = left, left, right

            while i <= high:
                if result[i] < pivot:
                    result[low], result[i] = result[i], result[low]
                    low += 1
                    i += 1
                elif pivot < result[i]:
                    result[high], result[i] = result[i], result[high]
                    high -= 1
                else:
                    i += 1

            # Меньшую часть обрабатываем сразу, большую откладываем.
            if low - left < right - high:
                stack.append((high + 1, right))
                right = low - 1
            else:
                stack.append((left, low - 1))
                left = high + 1

    return result
