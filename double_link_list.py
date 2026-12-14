class Node:
    def __init__(self, data=None):
        self.data = data
        self.prev = None
        self.next = None

class DoubleLinkList:
    def __init__(self):
        # 양 끝에 빈 노드를 두면 첫 항목이나 마지막 항목도 같은 방식으로 뺄 수 있다.
        self.head = Node()
        self.tail = Node()
        self.head.next = self.tail
        self.tail.prev = self.head
        self._size = 0

    def __len__(self) -> int:
        return self._size

    def is_empty(self) -> bool:
        return self._size == 0

    def insert_between(self, data, prev_node: Node, next_node: Node) -> Node:
        new_node = Node(data)
        new_node.prev = prev_node
        new_node.next = next_node
        prev_node.next = new_node
        next_node.prev = new_node
        self._size += 1
        return new_node

    def insert_front(self, data) -> Node:
        return self.insert_between(data, self.head, self.head.next)

    def insert_back(self, data) -> Node:
        return self.insert_between(data, self.tail.prev, self.tail)

    def remove_node(self, node: Node):
        if node is None or node is self.head or node is self.tail:
            return None
        if node.prev is None or node.next is None:
            return None

        node.prev.next = node.next
        node.next.prev = node.prev
        node.prev = None
        node.next = None
        self._size -= 1

        return node.data

    def remove_front(self):
        if self.is_empty():
            return None

        return self.remove_node(self.head.next)

    def remove_back(self):
        if self.is_empty():
            return None

        return self.remove_node(self.tail.prev)

    def move_to_front(self, node: Node) -> None:
        if node is None or node is self.head or node is self.tail:
            return

        if node.prev is None or node.next is None:
            return

        if node is self.head.next:
            return

        # LRU 해시맵이 이 노드를 가리키고 있어서 같은 노드를 그대로 옮긴다.
        node.prev.next = node.next
        node.next.prev = node.prev

        first = self.head.next
        node.prev = self.head
        node.next = first
        self.head.next = node
        first.prev = node

    def iter_nodes(self):
        current = self.head.next
        while current is not self.tail:
            yield current
            current = current.next
