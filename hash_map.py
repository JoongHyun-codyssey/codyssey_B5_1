from double_link_list import DoubleLinkList

class Entry:
    def __init__(self, key, value):
        self.key = key
        self.value = value

class HashMap:

    LOAD_FACTOR_THRESHOLD = 0.75

    def __init__(self, initial_capacity: int = 16):
        self.capacity = max(4, initial_capacity)
        self.buckets = [DoubleLinkList() for _ in range(self.capacity)]
        self.count = 0

    def hash(self, key) -> int:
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
        self.capacity *= 2
        self.buckets = [DoubleLinkList() for _ in range(self.capacity)]

        for bucket in old_buckets:
            for node in bucket.iter_nodes():
                entry = node.data
                new_index = self.get_bucket_index(entry.key)
                self.buckets[new_index].insert_back(entry)

    def put(self, key, value) -> None:
        index = self.get_bucket_index(key)
        bucket = self.buckets[index]
        node = self.find_node(bucket, key)

        if node is not None:
            node.data.value = value
            return

        bucket.insert_back(Entry(key, value))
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