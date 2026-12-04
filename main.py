"""Command-line interface for the key-value store."""

import math
import shlex
import sys
import time

from store import Store


def typed(entry, kind, default):
    if entry is None:
        return default
    if entry[1] != kind:
        raise ValueError("wrong value type")
    return entry[2]


def string(entry):
    return typed(entry, "string", "")


def expiry(entry):
    return entry[3] if entry else None


def execute(db, command, args):
    match command, args:
        case "SET", [key, value]:
            db.write([[key, "string", value, None]])
            return ["OK"]
        case "GET", [key]:
            return [string(db.get(key))]
        case "DEL", [key]:
            if db.get(key) is None:
                return [0]
            db.write([[key]])
            return [1]
        case "EXISTS", [key]:
            return [int(db.get(key) is not None)]
        case "MSET", pairs if pairs and len(pairs) % 2 == 0:
            changes = [
                [key, "string", value, None]
                for key, value in zip(pairs[::2], pairs[1::2], strict=True)
            ]
            db.write(changes)
            return ["OK"]
        case "MGET", keys if keys:
            return [string(db.get(key)) for key in keys]
        case "EXPIRE", [key, seconds]:
            entry = db.get(key)
            if entry is None:
                return [0]
            deadline = time.time() + float(seconds)
            if not math.isfinite(deadline):
                raise ValueError("expiration must be finite")
            db.write([[*entry[:3], deadline]])
            return [1]
        case "TTL", [key]:
            entry = db.get(key)
            if entry is None:
                return [-2]
            deadline = expiry(entry)
            return [-1 if deadline is None else math.ceil(deadline - time.time())]
        case "RANGE", [start, end]:
            keys = sorted(
                key
                for key, _, _, deadline in db.rows
                if (deadline is None or deadline > time.time())
                and (not start or start <= key)
                and (not end or key <= end)
            )
            return [*keys, "END"]
        case "BEGIN", []:
            db.begin()
            return ["OK"]
        case (("COMMIT" | "ABORT"), []):
            db.end(command == "COMMIT")
            return ["OK"]
        case "HSET", [key, field, value]:
            entry = db.get(key)
            fields = typed(entry, "hash", []).copy()
            for index, (name, _) in enumerate(fields):
                if name == field:
                    fields[index] = [field, value]
                    added = 0
                    break
            else:
                fields.append([field, value])
                added = 1
            db.write([[key, "hash", fields, expiry(entry)]])
            return [added]
        case "HGET", [key, field]:
            fields = typed(db.get(key), "hash", [])
            return [next((value for name, value in fields if name == field), "")]
        case "HGETALL", [key]:
            fields = typed(db.get(key), "hash", [])
            return [*(item for pair in fields for item in pair), "END"]
        case (("LPUSH" | "RPUSH"), [key, value]):
            entry = db.get(key)
            values = typed(entry, "list", [])
            updated = [value, *values] if command == "LPUSH" else [*values, value]
            db.write([[key, "list", updated, expiry(entry)]])
            return [len(updated)]
        case "LPOP", [key]:
            entry = db.get(key)
            values = typed(entry, "list", [])
            if not values:
                return [""]
            value, *remaining = values
            changes = (
                [[key, "list", remaining, expiry(entry)]] if remaining else [[key]]
            )
            db.write(changes)
            return [value]
        case "LRANGE", [key, first, last]:
            values = typed(db.get(key), "list", [])
            start, stop = int(first), int(last)
            if stop < 0:
                stop += len(values)
            return [*values[start : max(0, stop + 1)], "END"]
        case (("INCR" | "DECR"), [key]):
            entry = db.get(key)
            number = int(typed(entry, "string", "0")) + (1 if command == "INCR" else -1)
            db.write([[key, "string", str(number), expiry(entry)]])
            return [number]
        case "FLUSHDB", []:
            db.write([[]])
            return ["OK"]
        case _:
            raise ValueError("unknown command or wrong number of arguments")


def main():
    db = Store()
    for line in sys.stdin:
        try:
            tokens = shlex.split(line)
            if not tokens:
                continue
            command, *args = tokens
            command = command.upper()
            if command == "EXIT" and not args:
                return
            for response in execute(db, command, args):
                print(response, flush=True)
        except ValueError as error:
            print(f"ERR {error}", flush=True)


if __name__ == "__main__":
    main()
