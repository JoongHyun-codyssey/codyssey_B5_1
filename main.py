from mini_redis import MiniRedis


def parse_command(line: str) -> list:
    tokens = []
    current = []
    in_quotes = False
    # SET key ""처럼 값이 비어 있어도 인자 하나로 세야 한다.
    has_token = False

    for ch in line:
        if ch == '"':
            in_quotes = not in_quotes
            has_token = True
        elif ch.isspace() and not in_quotes:
            if has_token:
                tokens.append("".join(current))
                current = []
                has_token = False
        else:
            current.append(ch)
            has_token = True

    if in_quotes:
        raise ValueError("unbalanced quotes")

    if has_token:
        tokens.append("".join(current))

    return tokens


def execute_command(redis: MiniRedis, tokens: list) -> str:
    raw_cmd = tokens[0]
    cmd = raw_cmd.upper()

    if cmd == "SET":
        if len(tokens) != 3:
            return f"(error) ERR wrong number of arguments for '{raw_cmd}' command"
        return redis.set(tokens[1], tokens[2])

    if cmd == "GET":
        if len(tokens) != 2:
            return f"(error) ERR wrong number of arguments for '{raw_cmd}' command"
        return redis.get(tokens[1])

    if cmd == "DEL":
        if len(tokens) != 2:
            return f"(error) ERR wrong number of arguments for '{raw_cmd}' command"
        return redis.delete(tokens[1])

    if cmd == "EXISTS":
        if len(tokens) != 2:
            return f"(error) ERR wrong number of arguments for '{raw_cmd}' command"
        return redis.exists(tokens[1])

    if cmd == "DBSIZE":
        if len(tokens) != 1:
            return f"(error) ERR wrong number of arguments for '{raw_cmd}' command"
        return redis.dbsize()

    if cmd == "KEYS":
        if len(tokens) != 1:
            return f"(error) ERR wrong number of arguments for '{raw_cmd}' command"
        return redis.keys()

    if cmd == "EXPIRE":
        if len(tokens) != 3:
            return f"(error) ERR wrong number of arguments for '{raw_cmd}' command"
        return redis.expire(tokens[1], tokens[2])

    if cmd == "TTL":
        if len(tokens) != 2:
            return f"(error) ERR wrong number of arguments for '{raw_cmd}' command"
        return redis.ttl(tokens[1])

    if cmd == "CONFIG":
        if len(tokens) != 4:
            return f"(error) ERR wrong number of arguments for '{raw_cmd}' command"
        if tokens[1].upper() == "SET" and tokens[2].lower() == "maxmemory":
            return redis.config_set_memory(tokens[3])
        return f"(error) ERR unknown command '{raw_cmd}'"

    if cmd == "INFO":
        if len(tokens) != 2:
            return f"(error) ERR wrong number of arguments for '{raw_cmd}' command"
        if tokens[1].lower() == "memory":
            return redis.info_memory()
        return f"(error) ERR unknown command '{raw_cmd}'"

    return f"(error) ERR unknown command '{raw_cmd}'"


def run_cli() -> None:
    redis = MiniRedis()

    while True:
        try:
            line = input("mini-redis> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break

        if not line:
            continue

        try:
            tokens = parse_command(line)
        except ValueError:
            print("(error) ERR invalid syntax (unbalanced quotes)")
            continue

        if not tokens:
            continue

        if tokens[0].lower() in ("exit", "quit"):
            break

        result = execute_command(redis, tokens)
        print(result)


if __name__ == "__main__":
    run_cli()
