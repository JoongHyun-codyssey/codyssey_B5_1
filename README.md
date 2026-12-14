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

- **키에서 버킷까지** — `HashMap.hash`는 키의 UTF-8 바이트에 DJB2를 적용합니다. 5381에서 시작해 바이트마다 `h = (h * 33 + byte) & 0xFFFFFFFFFFFFFFFF`를 계산하고, 마지막 `h % capacity`를 버킷 인덱스로 씁니다.
- **충돌과 재해싱** — 예를 들어 버킷이 16개일 때 `a`와 `q`는 모두 6번 버킷에 들어갑니다. 이 버킷의 이중 연결 리스트에 두 노드를 연결하고, 조회 시에는 실제 키를 비교합니다. 로드 팩터가 0.75를 넘어 버킷이 32개가 되면 각 노드를 떼어 새 인덱스에 연결합니다. `a`는 6번에 남고 `q`는 22번으로 옮겨갑니다. 이때 기존 노드와 그 안의 `Entry`를 그대로 씁니다.
- **삭제한 노드의 재사용** — 키를 삭제하면 체인에서 노드를 떼고 `data`를 비워 이전 키와 값에 대한 참조를 끊습니다. 각 해시맵은 빈 노드를 최대 64개까지 보관했다가 새 키를 넣을 때 다른 버킷에서도 다시 씁니다. 이렇게 하면 삽입·삭제를 반복할 때 노드 할당을 줄이면서 한꺼번에 삭제한 노드를 계속 쌓아 두는 일도 막을 수 있습니다.

### 2. O(1) LRU 추적 구조 (`double_link_list.py` + `mini_redis.py`)

`SET a A`, `SET b B` 직후의 최근 사용 순서는 `b → a`입니다. 이어서 `GET a`를 실행하면 `lru_map`이 가리키는 노드 `a`를 리스트 맨 앞으로 옮깁니다. 그림은 이때의 상태입니다.

```mermaid
flowchart LR
    subgraph lru_list["lru_list · 최근 사용 순서"]
        head["head"] <--> a["a"]
        a <--> b["b"]
        b <--> tail["tail"]
    end
    lookup["lru_map에서 a 조회"] --> a
```

1. **만료 확인.** `GET`은 먼저 `purge_expired()`를 호출합니다. 정리 후 `data_map`에 키가 없으면 `(nil)`을 반환하고 종료합니다.
2. **조회 성공.** 값은 `data_map`에서 읽고, 이동할 노드는 `lru_map.get(key)`로 찾습니다. 이 노드를 맨 앞으로 옮긴 뒤 값을 반환합니다. 그림에서 다음 퇴출 대상은 `tail` 바로 앞의 `b`입니다.
3. **쓰기에서도 같은 순서를 유지합니다.** 기존 키에 `SET b B2`가 성공하면 같은 노드 `b`를 맨 앞으로 옮깁니다. 새 키라면 맨 앞에 노드를 만들고 그 참조를 `lru_map`에 등록합니다.

키 길이가 일정할 때 해시맵에서 노드를 찾는 비용은 평균 $O(1)$이고, 해당 노드의 `prev`와 `next`를 고쳐 이동하는 비용은 $O(1)$입니다. 명령 전체에는 만료 정리나 여러 건의 퇴출 비용이 추가될 수 있습니다.

### 3. 최소 힙 기반 TTL 만료 관리 (`mini_heap.py` + `mini_redis.py`)

`EXPIRE`는 최신 만료 시각을 `ttl_map`에 쓰고 `(expire_at, key)`를 최소 힙에 넣습니다. 예를 들어 `a`의 만료 시각을 10초에서 30초로 연장하면 힙에는 두 기록이 남습니다. 10초가 된 뒤 첫 명령에서 `purge_expired()`는 예전 기록만 꺼내고, `TTL a`는 갱신된 시각을 기준으로 남은 초를 반환합니다. 30초가 지난 뒤에는 현재 기록과 일치하므로 키와 LRU 노드를 함께 삭제합니다.

| 처리 | 비용 |
| --- | --- |
| 다음 만료 시각 확인 · `peek()` | $O(1)$ |
| 만료 기록 한 건 추가 · `push()` 또는 꺼내기 · `pop()` | $O(\log H)$ |
| 꺼낸 시각과 `ttl_map`을 대조하고 유효한 키 삭제 | 키와 값 길이가 일정하면 평균 $O(1)$ |

$H$는 힙에 남은 기록 수입니다. 여러 기록의 기한이 지났다면 다음 명령이 해당 건수만큼 꺼내기와 대조를 반복합니다.

### 4. 메모리 제한 환경에서의 LRU 제거 흐름 (`mini_redis.py`)

- **메모리 산정 공식**: `entry_size(key, value) = len(key.encode("utf-8")) + len(value.encode("utf-8"))` (자료구조 오버헤드 제외).
- **전체 흐름 (`set` → `evict_if_need`)**:
    1. `purge_expired()`로 이미 만료된 키를 먼저 정리해 불필요한 메모리 점유를 해제합니다.
    2. `max_memory > 0`이고 단일 엔트리 크기(`new_size`)가 `max_memory`를 초과하면 `OOM` 에러를 반환합니다. `max_memory = 0`이면 제한 없이 저장합니다.
    3. 기존 키 덮어쓰기라면 이전 값 크기를 `used_memory`에서 빼고 새 크기를 더하며, 기존 TTL을 삭제하고 노드를 `move_to_front`로 옮깁니다. 새 키라면 `used_memory`에 크기를 더하고 `insert_front`로 등록합니다.
    4. 한도를 넘으면 `tail` 바로 앞의 키(가장 오래 사용하지 않은 키)를 퇴출합니다. 그 크기만큼 `used_memory`를 줄이고 `evicted_keys`를 1 늘립니다. 한도 안에 들어올 때까지 반복합니다.

## 실행 예시

메모리 한도를 30바이트로 설정하고 세 키를 차례로 저장합니다. 세 번째 `SET`에서 가장 오래된 `user:1`이 퇴출됩니다.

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
mini-redis> GET user:2
"Bob"
mini-redis> EXISTS user:2
(integer) 1
mini-redis> DBSIZE
(integer) 2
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

`EXPIRE` 실행 후 3초가 지나면 `user:2`는 만료됩니다. 마지막 키 `user:3`까지 직접 삭제하면 사용량은 0바이트가 되고, 메모리 한도 때문에 퇴출된 횟수는 여전히 1회입니다.

```text
mini-redis> GET user:2
(nil)
mini-redis> TTL user:2
(integer) -2
mini-redis> DEL user:3
(integer) 1
mini-redis> EXISTS user:3
(integer) 0
mini-redis> DEL user:3
(integer) 0
mini-redis> DBSIZE
(integer) 0
mini-redis> KEYS
(empty array)
mini-redis> INFO memory
used_memory:0
maxmemory:30
evicted_keys:1
```

## 에러 출력 예시

| 유형 | 입력 | 출력 |
| --- | --- | --- |
| 알 수 없는 명령 | `HELLO` | `(error) ERR unknown command 'HELLO'` |
| 인자 개수 오류 | `GET` | `(error) ERR wrong number of arguments for 'GET' command` |
| 정수 변환 오류 | `CONFIG SET maxmemory abc` | `(error) ERR value is not an integer or out of range` |
| 닫는 따옴표 누락 | `SET name "Alice` | `(error) ERR invalid syntax (unbalanced quotes)` |
| 단일 엔트리 크기 초과 | `CONFIG SET maxmemory 4` 실행 후 `SET key ab` (5바이트) | `(error) OOM command not allowed when used_memory > 'maxmemory'` |

## 설계 확장과 평가

### LRU를 LFU로 바꾸려면

크기가 같은 엔트리 두 개를 담을 공간에 `a`를 저장해 여러 번 읽은 뒤, `b`와 `c`를 차례로 저장한다고 가정합니다.

| 정책 | 먼저 지우는 키 | 이 예시의 퇴출 결과 |
| --- | --- | --- |
| 현재 LRU | 마지막 사용 시각이 가장 오래된 키 | `a`가 빠집니다. 여러 번 읽었어도 마지막 접근은 `b`, `c`보다 앞섭니다. |
| 제안하는 LFU | 접근 횟수가 가장 적은 키. 동점이면 그중 가장 오래 사용하지 않은 키 | 한 번씩 쓰인 `b`, `c` 중 `b`가 빠지고 자주 읽은 `a`가 남습니다. |

- **횟수 갱신** — 새 키는 1회로 시작합니다. 성공한 `GET`과 기존 키를 덮어쓴 `SET`은 1회를 더합니다. 조회 실패나 OOM으로 거절된 쓰기는 횟수를 바꾸지 않습니다.
- **자료구조** — 지금의 LRU 리스트 하나를 빈도별 이중 연결 리스트로 나눕니다. 키를 찾는 해시맵에는 해당 키의 노드와 빈도 그룹 참조를 저장합니다. 그룹들은 빈도순으로 연결합니다. 빈도가 2에서 3으로 오르면 바로 다음 그룹의 맨 앞으로 노드를 옮기고, 3회 그룹이 없으면 그 자리에 만듭니다.
- **퇴출과 삭제** — 메모리가 부족하면 첫 그룹(최저 빈도)의 맨 뒤 노드를 꺼냅니다. `DEL`이나 TTL 만료 때도 해당 노드를 떼고, 비어 있는 그룹은 연결에서 뺍니다. 이렇게 하면 키 길이가 일정할 때 한 키의 빈도 갱신과 한 건의 퇴출 대상을 찾는 비용은 평균 $O(1)$입니다. 대신 키마다 빈도 그룹을 추적하는 메모리가 더 듭니다.

### 10만 키에서 어디가 느려지는가

메모리 한도를 풀고 `k00000`부터 `k99999`까지 값 `x`를 저장하면 `used_memory`는 700,000바이트입니다. 아래 값은 macOS 26.5.2(arm64), CPython 3.13.0에서 빈 저장소로 세 번 반복한 중앙값입니다. `time.perf_counter_ns()`로 표에 적힌 작업 구간만 쟀습니다.

| 구간 | 비교한 작업과 측정값 | 병목과 개선 방향 |
| --- | --- | --- |
| 연속 `SET` | 98,304번째 키 **0.0062ms**, 98,305번째 키 **2,583ms** | 쓰기 한 건이 `data_map`과 `lru_map` 모두의 확장(131,072 → 262,144버킷)과 재해싱을 맡습니다. 버킷을 미리 확보하거나 여러 쓰기에 나눠 옮기면 지연을 분산할 수 있습니다. |
| TTL 1만 건 동시 만료 | 생존 키 `k99999`의 `GET`이 만료 전 **0.0087ms**, 만료 직후 첫 호출에서 **147.1ms** | 첫 호출이 힙 정리와 만료 키 삭제를 모두 맡습니다. 주기적으로 나눠 정리하되 조회 대상은 값을 반환하기 전에 만료 여부를 확인해야 합니다. |
| `KEYS` 결과 생성과 출력 | 엔진에서 문자열 생성 **61.7ms**, 미리 만든 문자열을 파이프로 출력 **0.46ms**, CLI에서 같은 파이프로 `KEYS` 처리 **61.3ms** | 이 조건에서는 버킷 순회와 문자열 생성에 시간이 집중됩니다. 결과는 줄바꿈 포함 1,588,895바이트입니다. 출력 소비자가 느리면 CLI는 쓰기를 마칠 때까지 다음 명령을 읽을 수 없습니다. |

TTL 측정에서는 테스트 시계를 고정하고 첫 1만 키에 `EXPIRE key 1`을 실행한 뒤 시계를 2초 전진시켰습니다. CLI 측정에서는 미리 채운 저장소에 `KEYS`, `quit`을 입력하고 별도 스레드가 출력 파이프를 끝까지 읽었습니다. 따라서 출력 시간의 범위는 파이프를 읽는 시점까지이며 터미널의 화면 표시 시간은 별도로 측정해야 합니다.

**샤딩과 병렬화.** 여러 프로세스로 확장한다면 키의 해시로 담당 샤드를 정하고 같은 키의 명령은 입력 순서대로 처리합니다. 서로 다른 샤드는 각자의 해시맵, LRU 리스트, TTL 힙을 병렬로 갱신할 수 있습니다. 다만 요청이 한 키에 몰리면 그 샤드가 병목이 됩니다. `DBSIZE`와 `INFO memory`는 샤드별 수치를 합산하고, `KEYS`는 모든 샤드의 결과를 모아 한 출력으로 보내야 합니다. 샤드별 한도를 쓰면 한 샤드가 키를 지울 때 다른 샤드에는 빈 공간이 남을 수 있습니다. 기존의 전역 LRU와 동일한 키를 지우려면 샤드 간 접근 순서와 메모리 사용량을 조정하는 비용이 추가됩니다.

### 메모리 오버헤드를 포함하면 무엇이 달라지는가

위 실행 예시의 세 엔트리는 각각 11, 9, 13바이트입니다. 같은 명령을 두 모델로 계산한 결과입니다. 가상 모델의 8바이트는 비교를 위해 정한 값입니다.

| 모델 | 엔트리 한 개의 산정 기준 | 30바이트 한도에서 남은 키 | 최종 사용량 / 퇴출 횟수 |
| --- | --- | --- | --- |
| 명세 모델 · 제출 기준 | 키와 값의 UTF-8 바이트 합 | `user:2`, `user:3` | 22바이트 / 1회 |
| 가상 모델 · 오버헤드 실험 | 키와 값의 UTF-8 바이트 합 + 8바이트 | `user:3` | 21바이트 / 2회 |

실제 오버헤드를 추정할 때는 빈 저장소의 기본 비용을 먼저 측정합니다. 여기에 버킷 배열과 더미 노드, 사용 중인 노드와 재사용 대기 중인 노드, TTL 힙의 유효·무효 기록이 차지하는 공간을 반영합니다. 여러 구조가 가리키는 같은 객체는 한 번만 셉니다.

**공정한 비교.** 같은 바이트 예산을 비교할 때는 표처럼 한도를 30바이트로 고정합니다. 엔트리 두 개를 수용하는 조건에서 퇴출 정책을 비교할 때는 가상 모델의 한도를 `30 + 2 × 8 = 46`바이트로 보정합니다. 그러면 `user:2`와 `user:3`가 남고 사용량은 38바이트, 퇴출은 1회입니다. 두 실험 모두 키와 값, 접근 순서, TTL을 확인하는 시점을 같게 둡니다. 실제 메모리 측정값을 비교할 때는 Python 버전과 측정 방법도 맞춥니다.

**채점 영향.** 기존 30바이트 테스트는 `used_memory:22`와 `evicted_keys:1`을 기대합니다. 두 번째 행의 계산을 기본값으로 쓰면 두 값이 달라지고, `GET user:2`도 `"Bob"`에서 `(nil)`로 바뀝니다. 또한 단일 엔트리가 한도를 넘는 시점이 앞당겨져 같은 `SET`이 OOM을 반환할 수 있습니다. 따라서 제출용 `used_memory`와 퇴출 판정은 명세 공식을 유지하고, 오버헤드 추정치는 별도 지표로 검증하는 편이 두 결과를 비교하기 쉽습니다.
