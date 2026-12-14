# Mini Redis (CLI In-Memory Key-Value Store)

Python 내장 컬렉션(`dict`, `set`, `collections`)을 사용하지 않고 **이중 연결 리스트**, **해시맵(체이닝)**, **최소 힙**을 직접 구현해 완성한 CLI 기반 Mini Redis입니다.

## 프로젝트 구조

```text
.
├── double_link_list.py  # O(1) 삽입/삭제/이동을 지원하는 이중 연결 리스트
├── hash_map.py          # DJB2 해시, 체이닝, 로드 팩터(0.75) 리사이징 해시맵
├── mini_heap.py         # (expire_at, key) 관리용 최소 힙
├── mini_redis.py        # String 명령어, 메모리/LRU 제거, 힙 기반 TTL 엔진
├── main.py              # 따옴표 파싱과 표준 에러 처리를 포함한 REPL CLI
└── test_mini_redis.py   # 자료구조 단위 테스트 및 명세/엣지 케이스 통합 테스트
```

## 실행 및 테스트 방법

- **요구 환경**: Python 3.8 이상 (외부 라이브러리 없음)

```bash
# CLI 실행 (종료: exit 또는 quit)
python3 main.py

# 전체 단위/통합 테스트 실행
python3 -m unittest test_mini_redis.py -v
```

## 지원 명령어

| 분류   | 명령어                       | 설명                                                   |
| ------ | ---------------------------- | ------------------------------------------------------ |
| String | `SET key value`              | 키에 값 저장 (덮어쓰기 시 기존 TTL 초기화, LRU 갱신)   |
| String | `GET key`                    | 값 조회 (성공 시에만 LRU 갱신, 없거나 만료 시 `(nil)`) |
| String | `DEL key`                    | 데이터·LRU·TTL 구조에서 키 일괄 삭제                   |
| String | `EXISTS key`                 | 키 존재 여부 확인 (`1` 또는 `0`)                       |
| String | `DBSIZE`                     | 현재 저장된 전체 키 개수 반환                          |
| String | `KEYS`                       | 현재 저장된 전체 키 목록 출력                          |
| Memory | `CONFIG SET maxmemory bytes` | 최대 메모리 제한 설정 (`0`은 무제한)                   |
| Memory | `INFO memory`                | `used_memory`, `maxmemory`, `evicted_keys` 출력        |
| TTL    | `EXPIRE key seconds`         | 키 만료 시간(초) 설정 (`0` 이하는 즉시 만료)           |
| TTL    | `TTL key`                    | 남은 만료 시간(초) 조회 (`-2`: 없음, `-1`: 만료 없음)  |

## 핵심 설계 원리

### 1. 해시맵: 해시 함수와 체이닝 충돌 해결 (`hash_map.py`)

- **해시 함수 (`HashMap.hash`)**: 키를 UTF-8 바이트로 변환한 뒤 매 바이트마다 `h * 33 + byte`를 누적하는 **DJB2 해시**를 64비트 마스크(`0xFFFFFFFFFFFFFFFF`)와 함께 적용해 문자 순서까지 반영되도록 설계했습니다. 최종 버킷 인덱스는 `hash(key) % capacity`로 계산합니다.
- **충돌 해결 (Chaining)**: 각 버킷에 직접 구현한 `DoubleLinkList`를 배치해, 서로 다른 키가 같은 버킷에 매핑되더라도 연결 리스트에 `Entry(key, value)` 노드를 이어 붙여 충돌을 해결합니다.
- **리사이징 (`HashMap.resize`)**: `count / capacity > 0.75`가 되면 버킷 배열 크기를 2배로 늘리고 기존 모든 엔트리를 새 `capacity` 기준으로 재배치(Rehashing)하여 평균 $O(1)$ 탐색 성능을 유지합니다.

### 2. O(1) LRU 추적 구조 (`double_link_list.py` + `mini_redis.py`)

- 이중 연결 리스트만 쓰면 특정 키의 노드를 찾는 데 $O(N)$이 걸리고, 해시맵만 쓰면 가장 오래된 키를 찾는 데 $O(N)$이 걸립니다.
- 이를 해결하기 위해 두 구조를 조합했습니다.
    - `lru_list` (`DoubleLinkList`): `head` 쪽에 가장 최근 사용한 키, `tail` 쪽에 가장 오래된 키를 유지합니다. 더미 `head`/`tail` 노드를 두어 경계 분기 없이 `insert_front`, `move_to_front`, `remove_back`, `remove_node`를 모두 $O(1)$로 처리합니다.
    - `lru_map` (`HashMap`): `key -> Node` 참조를 저장합니다.
- 기존 키를 조회하거나 덮어쓸 때, 키 길이가 일정하다면 `lru_map`에서 노드를 찾는 데 평균 $O(1)$이 걸립니다. 찾은 노드를 리스트 맨 앞으로 옮기거나 맨 뒤의 노드 하나를 꺼내는 데에는 각각 $O(1)$이 걸립니다. `GET`과 `SET`의 전체 실행 시간에는 만료 기록을 정리하는 비용도 포함되며, `SET`은 메모리 제한에 따라 여러 키를 제거할 수 있습니다.

### 3. 최소 힙 기반 TTL 만료 관리 (`mini_heap.py` + `mini_redis.py`)

- `ttl_heap`은 `(expire_at, key)`를 저장합니다. `peek()`으로 가장 이른 만료 시각을 $O(1)$에 확인하고, 그 시각이 아직 오지 않았다면 검사를 끝냅니다. 시각이 지난 기록은 하나씩 꺼냅니다. 힙에 기록이 $N$개일 때 `pop()` 한 번의 비용은 $O(\log N)$입니다.
- **지연 삭제 (Lazy Deletion)**: `DEL`, `SET` 덮어쓰기, `EXPIRE` 재설정으로 기존 만료 시각이 무효화될 때마다 힙 중간을 $O(N)$으로 찾아 지우지 않습니다. 대신 최신 만료 시각 원본인 `ttl_map`만 갱신/삭제하고, `purge_expired()`에서 힙에서 꺼낸 `expire_at`이 `ttl_map.get(key)`와 정확히 일치할 때만 실제 키를 삭제합니다.

### 4. 메모리 제한 환경에서의 LRU 제거 흐름 (`mini_redis.py`)

- **메모리 산정 공식**: `entry_size(key, value) = len(key.encode("utf-8")) + len(value.encode("utf-8"))` (자료구조 오버헤드 제외).
- **전체 흐름 (`set` → `evict_if_need`)**:
    1. `purge_expired()`로 이미 만료된 키를 먼저 정리해 불필요한 메모리 점유를 해제합니다.
    2. `max_memory > 0`이고 단일 엔트리 크기(`new_size`)가 `max_memory`를 초과하면 `OOM` 에러를 반환합니다. `max_memory = 0`이면 제한 없이 저장합니다.
    3. 기존 키 덮어쓰기라면 이전 값 크기를 `used_memory`에서 빼고 새 크기를 더하며, 기존 TTL을 삭제하고 노드를 `move_to_front`로 옮깁니다. 새 키라면 `used_memory`에 크기를 더하고 `insert_front`로 등록합니다.
    4. `max_memory > 0`이고 `used_memory > max_memory`인 동안 `lru_list.remove_back()`으로 가장 오래된 키부터 꺼내 `data_map`, `lru_map`, `ttl_map`에서 제거하고, 해당 엔트리 크기만큼 `used_memory`를 차감하며 `evicted_keys`를 1씩 증가시킵니다.

## 실행 예시

```text
mini-redis> CONFIG SET maxmemory 30
OK
mini-redis> SET user:1 "Alice"
OK
mini-redis> SET user:2 "Bob"
OK
mini-redis> SET user:3 "Charlie"
OK
mini-redis> GET user:1
(nil)
mini-redis> INFO memory
used_memory:22
maxmemory:30
evicted_keys:1
mini-redis> KEYS
1. "user:2"
2. "user:3"
mini-redis> EXPIRE user:2 3
(integer) 1
mini-redis> TTL user:2
(integer) 2
```

`EXPIRE` 실행 후 3초가 지나면 같은 키를 조회해 만료 결과를 확인할 수 있습니다.

```text
mini-redis> GET user:2
(nil)
mini-redis> TTL user:2
(integer) -2
```

## 에러 출력 예시

```text
mini-redis> CONFIG SET maxmemory abc
(error) ERR value is not an integer or out of range
mini-redis> GET
(error) ERR wrong number of arguments for 'GET' command
mini-redis> HELLO
(error) ERR unknown command 'HELLO'
```
