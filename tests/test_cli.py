"""Black-box tests that exercise the same stdin/stdout entry point as Gradebot."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

MAIN = Path(__file__).resolve().parents[1] / "main.py"


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.workdir = Path(directory.name)

    def run_cli(self, *commands):
        result = subprocess.run(
            [sys.executable, str(MAIN)],
            cwd=self.workdir,
            input="\n".join(commands) + "\n",
            capture_output=True,
            text=True,
            check=True,
            timeout=5,
        )
        self.assertEqual(result.stderr, "")
        return result.stdout.splitlines()

    def test_create_overwrite_and_restart(self):
        self.assertEqual(self.run_cli("EXIT"), [])
        self.assertTrue((self.workdir / "data.db").exists())
        self.assertEqual(self.run_cli("SET a one", "SET a two"), ["OK", "OK"])
        self.assertEqual(self.run_cli("GET a", "GET missing"), ["two", ""])

    def test_batch_range_delete_and_flush(self):
        self.assertEqual(
            self.run_cli(
                "MSET c 3 a 1 b 2",
                "MGET b a missing",
                'RANGE "" b',
                "EXISTS b",
                "DEL b",
                "EXISTS b",
                "DEL b",
            ),
            ["OK", "2", "1", "", "a", "b", "END", "1", "1", "0", "0"],
        )
        self.assertEqual(self.run_cli("GET b", "RANGE a c"), ["", "a", "c", "END"])
        self.assertEqual(self.run_cli("FLUSHDB"), ["OK"])
        self.assertEqual(self.run_cli('RANGE "" ""'), ["END"])

    def test_expiry(self):
        self.assertEqual(
            self.run_cli("SET a value", "TTL a", "EXPIRE a 60", "GET a"),
            ["OK", "-1", "1", "value"],
        )
        self.assertEqual(self.run_cli("GET a", "EXPIRE a 0"), ["value", "1"])
        self.assertEqual(self.run_cli("GET a", "TTL a", "EXISTS a"), ["", "-2", "0"])

    def test_commit_abort_and_unclosed_transaction(self):
        self.assertEqual(
            self.run_cli(
                "BEGIN",
                "SET a staged",
                "GET a",
                "ABORT",
                "GET a",
                "BEGIN",
                "MSET a one b two",
                "COMMIT",
                "BEGIN",
                "FLUSHDB",
                "EXIT",
            ),
            ["OK", "OK", "staged", "OK", "", "OK", "OK", "OK", "OK", "OK"],
        )
        self.assertEqual(self.run_cli("MGET a b"), ["one", "two"])
        records = (self.workdir / "data.db").read_text().splitlines()
        self.assertEqual([len(json.loads(record)) for record in records], [2])

    def test_hash_list_and_counters_survive_restart(self):
        self.assertEqual(
            self.run_cli(
                "HSET user name Ana",
                "HSET user name Lee",
                "HSET user city Denton",
                "RPUSH queue b",
                "LPUSH queue a",
                "RPUSH queue c",
                "INCR counter",
                "INCR counter",
                "DECR counter",
            ),
            ["1", "0", "1", "1", "2", "3", "1", "2", "1"],
        )
        self.assertEqual(
            self.run_cli(
                "HGET user name",
                "HGETALL user",
                "LRANGE queue 1 -1",
                "GET counter",
            ),
            ["Lee", "name", "Lee", "city", "Denton", "END", "b", "c", "END", "1"],
        )

    def test_pop_persists(self):
        self.assertEqual(
            self.run_cli("RPUSH queue a", "RPUSH queue b", "LPOP queue"),
            ["1", "2", "a"],
        )
        self.assertEqual(
            self.run_cli("LPOP queue", "LPOP queue", "EXISTS queue"), ["b", "", "0"]
        )

    def test_partial_record_recovery(self):
        self.run_cli("SET a one")
        with (self.workdir / "data.db").open("ab") as log:
            log.write(b'[["a",')
        self.assertEqual(self.run_cli("GET a", "SET b two"), ["one", "OK"])
        self.assertEqual(self.run_cli("MGET a b"), ["one", "two"])


if __name__ == "__main__":
    unittest.main()
