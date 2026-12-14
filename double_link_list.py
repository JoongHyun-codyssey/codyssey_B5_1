class Node:
    def __init__(self, data=None):
        # 버킷 노드는 data에 Entry를, LRU 노드는 키를 담는다.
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
        return self._link_between(Node(data), prev_node, next_node)

    def _link_between(self, node: Node, prev_node: Node, next_node: Node) -> Node:
        node.prev = prev_node
        node.next = next_node
        prev_node.next = node
        next_node.prev = node
        self._size += 1
        return node

    def append_node(self, node: Node) -> None:
        # 분리한 노드를 버킷이나 재사용 목록의 맨 뒤에 붙인다.
        if node.prev is not None or node.next is not None:
            raise ValueError("node is already linked")
        self._link_between(node, self.tail.prev, self.tail)

    def insert_front(self, data) -> Node:
        return self.insert_between(data, self.head, self.head.next)

    def insert_back(self, data) -> Node:
        return self.insert_between(data, self.tail.prev, self.tail)

    def remove_node(self, node: Node):
        if node is None or node is self.head or node is self.tail:
            return None
        if node.prev is None or node.next is None:
            return None

        # prev와 next로 양옆을 바로 찾으므로 노드를 떼는 데 O(1)이 걸린다.
        node.prev.next = node.next
        node.next.prev = node.prev
        node.prev = None
        node.next = None
        self._size -= 1

        return node.data

    def pop_front_node(self):
        if self.is_empty():
            return None
        node = self.head.next
        self.remove_node(node)
        return node

    def remove_front(self):
        node = self.pop_front_node()
        return node.data if node is not None else None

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
