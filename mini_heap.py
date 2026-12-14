class MiniHeap:
    def __init__(self):
        self.heap = []

    def push(self, item) -> None:
        self.heap.append(item)
        self._heapify_up(len(self.heap) - 1)

    def pop(self):
        if not self.heap:
            return None

        if len(self.heap) == 1:
            return self.heap.pop()

        min_item = self.heap[0]
        # 마지막 항목으로 빈자리를 채우면 배열 전체를 한 칸씩 당길 필요가 없다.
        self.heap[0] = self.heap.pop()
        self._heapify_down(0)

        return min_item

    def peek(self):
        if not self.heap:
            return None
        
        return self.heap[0]

    def size(self) -> int:
        return len(self.heap)

    def __len__(self):
        return len(self.heap)

    def _heapify_up(self, index: int) -> None:
        while index > 0:
            parent = (index - 1) // 2

            if self.heap[index] < self.heap[parent]:
                self.heap[index], self.heap[parent] = (
                    self.heap[parent],
                    self.heap[index]
                )

                index = parent

            else:
                break

    def _heapify_down(self, index: int) -> None:
        n = len(self.heap)

        while True:
            smallest = index
            left = 2 * index + 1
            right = 2 * index + 2

            # 두 자식 중 더 작은 쪽을 올려야 부모가 양쪽 자식보다 커지지 않는다.
            if left < n and self.heap[left] < self.heap[smallest]:
                smallest = left

            if right < n and self.heap[right] < self.heap[smallest]:
                smallest = right

            if smallest != index:
                self.heap[index], self.heap[smallest] = (
                    self.heap[smallest],
                    self.heap[index]
                )

                index = smallest

            else:
                break
