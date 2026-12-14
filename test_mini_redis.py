import time
import unittest

from double_link_list import DoubleLinkList
from hash_map import HashMap
from main import execute_command, parse_command
from mini_heap import MiniHeap
from mini_redis import MiniRedis


class TestDoubleLinkList(unittest.TestCase):
    """이중 연결 리스트의 O(1) 삽입/삭제/이동 연산을 검증한다."""

    def test_insert_remove_and_move_to_front(self):
        dll = DoubleLinkList()
        self.assertTrue(dll.is_empty())
        self.assertIsNone(dll.remove_front())
        self.assertIsNone(dll.remove_back())

        n1 = dll.insert_front("a")
        n2 = dll.insert_front("b")
        n3 = dll.insert_back("c")
        # 현재 순서: b -> a -> c
        self.assertEqual(len(dll), 3)

        dll.move_to_front(n3)
        # 현재 순서: c -> b -> a
        self.assertEqual(dll.remove_front(), "c")
        self.assertEqual(dll.remove_back(), "a")
        self.assertEqual(dll.remove_node(n2), "b")
        self.assertTrue(dll.is_empty())


class TestHashMap(unittest.TestCase):
    """해시맵의 기본 연산, 덮어쓰기, 로드 팩터 초과 리사이징을 검증한다."""

    def test_put_get_remove_and_resize(self):
        hm = HashMap(initial_capacity=16)

        # 13개 삽입 시 로드 팩터(13/16 = 0.8125 > 0.75) 초과로 32로 확장되어야 함
        for i in range(13):
            hm.put(f"key:{i}", f"val:{i}")

        self.assertEqual(hm.size(), 13)
        self.assertEqual(hm.capacity, 32)

        for i in range(13):
            self.assertTrue(hm.contains(f"key:{i}"))
            self.assertEqual(hm.get(f"key:{i}"), f"val:{i}")

        # 기존 키 덮어쓰기 시 개수는 그대로 유지
        hm.put("key:0", "updated")
        self.assertEqual(hm.size(), 13)
        self.assertEqual(hm.get("key:0"), "updated")

        # 삭제 검증
        self.assertTrue(hm.remove("key:0"))
        self.assertFalse(hm.remove("key:0"))
        self.assertFalse(hm.contains("key:0"))
        self.assertEqual(hm.size(), 12)

    def test_collision_nodes_move_to_new_buckets_on_resize(self):
        hm = HashMap(initial_capacity=4)
        for key in ("a", "e", "i"):
            hm.put(key, key.upper())
        old_bucket = hm.buckets[hm.get_bucket_index("a")]
        nodes = list(old_bucket.iter_nodes())
        self.assertEqual([node.data.key for node in nodes], ["a", "e", "i"])

        hm.put("m", "M")
        self.assertEqual(hm.capacity, 8)
        self.assertTrue(old_bucket.is_empty())
        for key, node in zip(("a", "e", "i"), nodes):
            bucket = hm.buckets[hm.get_bucket_index(key)]
            self.assertIs(hm.find_node(bucket, key), node)
            self.assertEqual(hm.get(key), key.upper())

    def test_deleted_nodes_are_cleared_and_reused_within_limit(self):
        hm = HashMap()
        keys = [str(i) for i in range(hm.NODE_POOL_LIMIT + 1)]
        for key in keys:
            hm.put(key, key)
        for key in keys:
            self.assertTrue(hm.remove(key))
        self.assertEqual(hm.size(), 0)
        pooled = list(hm._free_nodes.iter_nodes())
        self.assertEqual(len(pooled), hm.NODE_POOL_LIMIT)
        self.assertTrue(all(node.data is None for node in pooled))

        hm.put("new", "value")
        bucket = hm.buckets[hm.get_bucket_index("new")]
        self.assertIn(hm.find_node(bucket, "new"), pooled)
        self.assertEqual(hm.get("new"), "value")
        self.assertEqual(hm.keys(), ["new"])


class TestMiniHeap(unittest.TestCase):
    """최소 힙의 (expire_at, key) 정렬 순서를 검증한다."""

    def test_push_peek_pop_order(self):
        heap = MiniHeap()
        self.assertIsNone(heap.peek())
        self.assertIsNone(heap.pop())

        heap.push((30.0, "c"))
        heap.push((10.0, "a"))
        heap.push((20.0, "b"))

        self.assertEqual(heap.size(), 3)
        self.assertEqual(heap.peek(), (10.0, "a"))
        self.assertEqual(heap.pop(), (10.0, "a"))
        self.assertEqual(heap.pop(), (20.0, "b"))
        self.assertEqual(heap.pop(), (30.0, "c"))
        self.assertEqual(heap.size(), 0)


class TestMiniRedis(unittest.TestCase):
    """MiniRedis의 명령어, 메모리/LRU, TTL 엣지 케이스를 검증한다."""

    def test_spec_lru_memory_scenario(self):
        """명세 8번 예시 시나리오: maxmemory 30 초과 시 user:1 LRU 제거."""
        r = MiniRedis()
        self.assertEqual(r.config_set_memory("30"), "OK")
        self.assertEqual(r.set("user:1", "Alice"), "OK")    # 6 + 5 = 11
        self.assertEqual(r.set("user:2", "Bob"), "OK")      # 6 + 3 = 9  (누적 20)
        self.assertEqual(r.set("user:3", "Charlie"), "OK")  # 6 + 7 = 13 (33 > 30 -> user:1 제거 -> 22)

        self.assertEqual(r.get("user:1"), "(nil)")
        self.assertEqual(
            r.info_memory(),
            "used_memory:22\nmaxmemory:30\nevicted_keys:1",
        )
        self.assertEqual(r.dbsize(), "(integer) 2")

    def test_get_updates_lru_order(self):
        """GET으로 조회한 키는 최근 사용으로 갱신되어 LRU 제거 대상에서 밀려난다."""
        r = MiniRedis()
        r.config_set_memory("20")
        r.set("user:1", "Alice")  # 11
        r.set("user:2", "Bob")    # 9 (합 20)

        # user:1을 조회하면 이제 가장 오래된 키는 user:2가 됨
        self.assertEqual(r.get("user:1"), '"Alice"')
        r.set("user:3", "Kim")    # 9 -> user:2(9) 제거 -> user:1(11) + user:3(9) = 20

        self.assertEqual(r.get("user:1"), '"Alice"')
        self.assertEqual(r.get("user:2"), "(nil)")
        self.assertEqual(r.get("user:3"), '"Kim"')

    def test_single_entry_oom_keeps_existing_data(self):
        """단일 엔트리 자체가 maxmemory를 초과하면 OOM을 반환하고 기존 데이터를 유지한다."""
        r = MiniRedis()
        r.config_set_memory("10")
        r.set("a", "123")  # 4 bytes

        res = r.set("too_long_key", "too_long_value")
        self.assertEqual(
            res, "(error) OOM command not allowed when used_memory > 'maxmemory'"
        )
        self.assertEqual(r.get("a"), '"123"')
        self.assertEqual(r.dbsize(), "(integer) 1")

    def test_utf8_memory_calculation(self):
        """한글 등 멀티바이트 문자는 UTF-8 바이트 길이로 used_memory를 계산한다."""
        r = MiniRedis()
        r.set("k", "가나")  # 'k'(1) + '가나'(6) = 7 bytes
        self.assertEqual(
            r.info_memory(),
            "used_memory:7\nmaxmemory:0\nevicted_keys:0",
        )

    def test_ttl_expiration_and_edge_cases(self):
        """TTL 만료, 없는 키 EXPIRE, 0 이하 즉시 만료, SET 덮어쓰기 TTL 초기화를 검증한다."""
        r = MiniRedis()

        # 없는 키에 EXPIRE / TTL
        self.assertEqual(r.expire("ghost", "5"), "(integer) 0")
        self.assertEqual(r.ttl("ghost"), "(integer) -2")

        # TTL 없는 키
        r.set("k1", "v1")
        self.assertEqual(r.ttl("k1"), "(integer) -1")

        # 덮어쓰기 시 기존 TTL 초기화
        self.assertEqual(r.expire("k1", "10"), "(integer) 1")
        self.assertEqual(r.set("k1", "v1_new"), "OK")
        self.assertEqual(r.ttl("k1"), "(integer) -1")

        # 0 이하 seconds는 즉시 만료
        self.assertEqual(r.expire("k1", "0"), "(integer) 1")
        self.assertEqual(r.get("k1"), "(nil)")
        self.assertEqual(r.ttl("k1"), "(integer) -2")

        # 실제 1초 만료 테스트 (만료는 evicted_keys에 포함되지 않아야 함)
        r.set("temp", "bye")
        self.assertEqual(r.expire("temp", "1"), "(integer) 1")
        time.sleep(1.1)
        self.assertEqual(r.get("temp"), "(nil)")
        self.assertEqual(r.ttl("temp"), "(integer) -2")
        self.assertEqual(
            r.info_memory(),
            "used_memory:0\nmaxmemory:0\nevicted_keys:0",
        )

    def test_del_cleans_all_structures(self):
        """DEL 실행 시 데이터, 메모리, TTL이 모두 정리된다."""
        r = MiniRedis()
        r.set("a", "1234")
        r.expire("a", "30")
        self.assertEqual(r.delete("a"), "(integer) 1")
        self.assertEqual(r.delete("a"), "(integer) 0")
        self.assertEqual(r.exists("a"), "(integer) 0")
        self.assertEqual(r.ttl("a"), "(integer) -2")
        self.assertEqual(
            r.info_memory(),
            "used_memory:0\nmaxmemory:0\nevicted_keys:0",
        )


class TestCLI(unittest.TestCase):
    """CLI 명령어 파싱(따옴표)과 표준 에러 형식을 검증한다."""

    def test_parse_command_quotes(self):
        self.assertEqual(parse_command('SET user:1 "Alice"'), ["SET", "user:1", "Alice"])
        self.assertEqual(
            parse_command('SET msg "Hello World"'), ["SET", "msg", "Hello World"]
        )
        with self.assertRaises(ValueError):
            parse_command('SET msg "unclosed')

    def test_error_responses(self):
        r = MiniRedis()
        self.assertEqual(
            execute_command(r, ["CONFIG", "SET", "maxmemory", "abc"]),
            "(error) ERR value is not an integer or out of range",
        )
        self.assertEqual(
            execute_command(r, ["GET"]),
            "(error) ERR wrong number of arguments for 'GET' command",
        )
        self.assertEqual(
            execute_command(r, ["HELLO"]),
            "(error) ERR unknown command 'HELLO'",
        )


if __name__ == "__main__":
    unittest.main()
