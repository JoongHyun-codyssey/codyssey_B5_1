import time

from double_link_list import DoubleLinkList
from hash_map import HashMap
from mini_heap import MiniHeap

class MiniRedis:
    OOM_ERROR = "(error) OOM command not allowed when used_memory > 'maxmemory'"
    INT_ERROR = "(error) ERR value is not an integer or out of range"

    def __init__(self):
        self.data_map = HashMap()

        self.lru_list = DoubleLinkList()
        # 조회한 키를 바로 맨 앞으로 옮길 수 있게 노드 위치를 따로 기억한다.
        self.lru_map = HashMap()

        self.ttl_map = HashMap()
        self.ttl_heap = MiniHeap()

        self.used_memory = 0
        self.max_memory = 0
        self.evicted_keys = 0

    @staticmethod
    def entry_size(key: str, value: str) -> int:
        return len(key.encode("utf-8")) + len(value.encode("utf-8"))

    def delete_key(self, key: str) -> bool:
        if not self.data_map.contains(key):
            return False

        old_value = self.data_map.get(key)
        self.used_memory -= self.entry_size(key, old_value)
        self.data_map.remove(key)

        lru_node = self.lru_map.get(key)

        if lru_node is not None:
            self.lru_list.remove_node(lru_node)
            self.lru_map.remove(key)

        self.ttl_map.remove(key)

        return True

    def purge_expired(self) -> None:
        now = time.time()

        while self.ttl_heap.size() > 0:
            expire_at, key = self.ttl_heap.peek()

            if expire_at > now:
                break

            self.ttl_heap.pop()
            current_expire_at = self.ttl_map.get(key)

            # EXPIRE를 다시 호출하면 예전 만료 시각도 힙에 남는다.
            # 지금 등록된 시각과 같을 때만 키를 지운다.
            if current_expire_at is not None and current_expire_at == expire_at:
                self.delete_key(key)

    def evict_if_need(self) -> None:
        if self.max_memory <= 0:
            return

        while self.used_memory > self.max_memory:
            # 맨 뒤 키를 꺼낸 뒤 그 키의 바이트를 빼고 데이터와 LRU·TTL 참조를 지운다.
            oldest_key = self.lru_list.remove_back()
            if oldest_key is None:
                break

            old_value = self.data_map.get(oldest_key)

            if old_value is not None:
                self.used_memory -= self.entry_size(oldest_key, old_value)
                self.data_map.remove(oldest_key)

            self.lru_map.remove(oldest_key)
            self.ttl_map.remove(oldest_key)
            # 한 키의 정리가 끝나면 퇴출 1회를 센다. TTL 만료는 이 카운터에 들어가지 않는다.
            self.evicted_keys += 1

    def set(self, key: str, value: str) -> str:
        self.purge_expired()

        new_size = self.entry_size(key, value)

        # 새 값이 안 들어가더라도 기존 값은 남아 있어야 해서 덮어쓰기 전에 검사한다.
        if self.max_memory > 0 and new_size > self.max_memory:
            return self.OOM_ERROR

        if self.data_map.contains(key):
            old_value = self.data_map.get(key)
            self.used_memory -= self.entry_size(key, old_value)
            self.used_memory += new_size
            self.data_map.put(key, value)
            self.ttl_map.remove(key)

            lru_node = self.lru_map.get(key)
            if lru_node is not None:
                self.lru_list.move_to_front(lru_node)

        else:
            self.data_map.put(key, value)
            self.used_memory += new_size
            lru_node = self.lru_list.insert_front(key)
            self.lru_map.put(key, lru_node)

        self.evict_if_need()
        return 'OK'

    def get(self, key: str) -> str:
        self.purge_expired()

        if not self.data_map.contains(key):
            return '(nil)'

        value = self.data_map.get(key)
        lru_node = self.lru_map.get(key)

        if lru_node is not None:
            self.lru_list.move_to_front(lru_node)

        return f'"{value}"'

    def delete(self, key: str) -> str:
        self.purge_expired()

        deleted = self.delete_key(key)
        return "(integer) 1" if deleted else "(integer) 0"

    def exists(self, key: str) -> str:
        self.purge_expired()

        return "(integer) 1" if self.data_map.contains(key) else "(integer) 0"

    def dbsize(self) -> str:
        self.purge_expired()

        return f"(integer) {self.data_map.size()}"

    def keys(self) -> str:
        self.purge_expired()

        all_keys = self.data_map.keys()
        if not all_keys:
            return "(empty array)"

        lines = []

        for idx, key in enumerate(all_keys, start=1):
            lines.append(f'{idx}. "{key}"')

        return "\n".join(lines)

    def config_set_memory(self, raw_bytes: str) -> str:
        try:
            limit = int(raw_bytes)
        except ValueError:
            return self.INT_ERROR

        if limit < 0:
            return self.INT_ERROR

        self.purge_expired()
        self.max_memory = limit
        self.evict_if_need()

        return 'OK'

    def info_memory(self) -> str:
        self.purge_expired()

        return (
            f"used_memory:{self.used_memory}\n"
            f"maxmemory:{self.max_memory}\n"
            f"evicted_keys:{self.evicted_keys}"
        )

    def expire(self, key: str, raw_seconds: str) -> str:
        self.purge_expired()

        try:
            seconds = int(raw_seconds)
        except ValueError:
            return self.INT_ERROR

        if not self.data_map.contains(key):
            return '(integer) 0'

        if seconds <= 0:
            self.delete_key(key)
            return '(integer) 1'

        expire_at = time.time() + seconds
        self.ttl_map.put(key, expire_at)
        self.ttl_heap.push((expire_at, key))

        return '(integer) 1'

    def ttl(self, key: str) -> str:
        self.purge_expired()

        if not self.data_map.contains(key):
            return '(integer) -2'

        expire_at = self.ttl_map.get(key)

        if expire_at is None:
            return '(integer) -1'

        remaining = int(expire_at - time.time())

        if remaining < 0:
            remaining = 0

        return f'(integer) {remaining}'
