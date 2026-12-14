from double_link_list import DoubleLinkList

class Entry:
    def __init__(self, key, value):
        self.key = key
        self.value = value

class HashMap:
    LOAD_FACTOR_THRESHOLD = 0.75
    NODE_POOL_LIMIT = 64

    def __init__(self, initial_capacity: int = 16):
        self.capacity = max(4, initial_capacity)
        # 서로 다른 키가 같은 버킷에 들어오면 리스트에 이어 붙인다.
        self.buckets = [DoubleLinkList() for _ in range(self.capacity)]
        self.count = 0
        self._free_nodes = DoubleLinkList()

    def hash(self, key) -> int:
        # DJB2 계산을 반복할 때 해시값이 계속 커지지 않도록 하위 64비트만 남긴다.
        h = 5381
        for byte in str(key).encode('UTF-8'):
            h = (((h << 5) + h) + byte) & 0xFFFFFFFFFFFFFFFF

        return h

    def get_bucket_index(self, key) -> int:
        return self.hash(key) % self.capacity

    def find_node(self, bucket: DoubleLinkList, key):
        for node in bucket.iter_nodes():
            if node.data.key == key:
                return node
            
        return None

    def resize(self) -> None:
        old_buckets = self.buckets
        new_capacity = self.capacity * 2
        self.buckets = [DoubleLinkList() for _ in range(new_capacity)]
        self.capacity = new_capacity

        for bucket in old_buckets:
            while not bucket.is_empty():
                node = bucket.pop_front_node()
                # 버킷 수가 바뀌면 같은 키도 다른 버킷에 들어갈 수 있다.
                new_index = self.get_bucket_index(node.data.key)
                self.buckets[new_index].append_node(node)

    def put(self, key, value) -> None:
        index = self.get_bucket_index(key)
        bucket = self.buckets[index]
        node = self.find_node(bucket, key)

        if node is not None:
            node.data.value = value
            return

        entry = Entry(key, value)
        node = self._free_nodes.pop_front_node()
        if node is None:
            bucket.insert_back(entry)
        else:
            node.data = entry
            bucket.append_node(node)
        self.count += 1

        if self.count / self.capacity > self.LOAD_FACTOR_THRESHOLD:
            self.resize()

    def get(self, key, default=None):
        index = self.get_bucket_index(key)
        bucket = self.buckets[index]
        node = self.find_node(bucket, key)

        if node is None:
            return default

        return node.data.value

    def remove(self, key) -> bool:
        index = self.get_bucket_index(key)
        bucket = self.buckets[index]
        node = self.find_node(bucket, key)

        if node is None:
            return False

        bucket.remove_node(node)
        # 삭제된 키와 값은 해제될 수 있게 비우고 노드만 보관한다.
        node.data = None
        if len(self._free_nodes) < self.NODE_POOL_LIMIT:
            self._free_nodes.append_node(node)
        self.count -= 1
        return True

    def contains(self, key) -> bool:
        index = self.get_bucket_index(key)
        bucket = self.buckets[index]
        return self.find_node(bucket, key) is not None

    def keys(self) -> list:
        result = []
        for bucket in self.buckets:
            for node in bucket.iter_nodes():
                result.append(node.data.key)

        return result

    def size(self) -> int:
        return self.count

    def __len__(self) -> int:
        return self.count
