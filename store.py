"""List-backed index and durable batch log."""

import json
import os
import time
from pathlib import Path


class Store:
    def __init__(self, path="data.db"):
        self.path = Path(path)
        self.rows = []
        self.pending = None
        self.snapshot = None
        self.path.touch(exist_ok=True)
        with self.path.open("rb+") as log:
            while record := log.readline():
                if not record.endswith(b"\n"):
                    log.truncate(log.tell() - len(record))
                    break
                for change in json.loads(record):
                    self.apply(change)

    def apply(self, change):
        if not change:
            self.rows.clear()
            return
        key, *payload = change
        for index, row in enumerate(self.rows):
            if row[0] == key:
                if payload:
                    self.rows[index] = change
                else:
                    self.rows.pop(index)
                return
        if payload:
            self.rows.append(change)

    def append(self, changes):
        record = json.dumps(changes).encode() + b"\n"
        with self.path.open("ab") as log:
            log.write(record)
            log.flush()
            os.fsync(log.fileno())

    def write(self, changes):
        if self.pending is None:
            self.append(changes)
        else:
            self.pending.extend(changes)
        for change in changes:
            self.apply(change)

    def get(self, key):
        for entry in self.rows:
            if entry[0] == key:
                if entry[3] is None or entry[3] > time.time():
                    return entry
                break
        return None

    def begin(self):
        if self.pending is not None:
            raise ValueError("transaction already active")
        self.snapshot = self.rows.copy()
        self.pending = []

    def end(self, commit):
        if self.pending is None:
            raise ValueError("no active transaction")
        if commit:
            if self.pending:
                self.append(self.pending)
        else:
            self.rows = self.snapshot
        self.pending = self.snapshot = None
