# Persistent key-value store

A single-process Python CLI with a list-backed index. It creates `data.db`
in the working directory and replays its newline-delimited batches on startup.
Standalone changes and committed transactions are synced before acknowledgment.
A transaction sees its staged writes and discards them on abort or exit.
Expiration uses absolute timestamps so it survives restarting.

```sh
python3 -u main.py
```

Enter `SET color blue`, `GET color`, and `EXIT` on separate lines.
Use shell-style double quotes for values containing spaces. Missing scalar reads
print a blank line. `MGET` returns one line per key. `RANGE`, `HGETALL`, and
`LRANGE` end with `END`. `RANGE` and `LRANGE` use inclusive endpoints.
Quote an empty `RANGE` endpoint to leave that side unbounded.
`TTL` reports seconds remaining, `-1` for a persistent key, and `-2` for a
missing key.

Run the local checks with Python 3.12.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m ruff check .
.venv/bin/python -m ruff format --check .
.venv/bin/python -m unittest discover -s tests -v
```
