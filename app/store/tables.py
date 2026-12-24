"""Rows: stories, votes, saved links, source health, outages, usage and phones.

In Azure these are tables. On a laptop and in tests each table is one JSON file. A row is a plain
dictionary kept under a partition ("part") and a key.
"""

from __future__ import annotations

import json
import re
import threading
from pathlib import Path
from typing import Any, Protocol

from .blobs import LocalBlobs, read_json, write_json

Row = dict[str, Any]
# A table property holds at most 32,000 characters, so long rows are split across several.
PIECE = 30_000


class Tables(Protocol):
    def get(self, table: str, part: str, key: str) -> Row | None: ...
    def put(self, table: str, part: str, key: str, row: Row) -> None: ...
    def delete(self, table: str, part: str, key: str) -> None: ...
    def rows(self, table: str, part: str = "", since: str = "", until: str = "") -> list[Row]: ...


def safe_key(text: str) -> str:
    """Table keys can't hold / \\ # ? or control characters."""
    return re.sub(r"[/\\#?\x00-\x1f\x7f-\x9f]", "_", text)[:500]


class LocalTables:
    def __init__(self, root: Path) -> None:
        self._files = LocalBlobs(root)
        self._lock = threading.Lock()

    def _load(self, table: str) -> dict[str, Row]:
        return read_json(self._files, f"tables/{table}.json", {})

    def get(self, table: str, part: str, key: str) -> Row | None:
        return self._load(table).get(f"{safe_key(part)}|{safe_key(key)}")

    def put(self, table: str, part: str, key: str, row: Row) -> None:
        with self._lock:
            rows = self._load(table)
            rows[f"{safe_key(part)}|{safe_key(key)}"] = json.loads(json.dumps(row))
            write_json(self._files, f"tables/{table}.json", rows)

    def delete(self, table: str, part: str, key: str) -> None:
        with self._lock:
            rows = self._load(table)
            if rows.pop(f"{safe_key(part)}|{safe_key(key)}", None) is not None:
                write_json(self._files, f"tables/{table}.json", rows)

    def rows(self, table: str, part: str = "", since: str = "", until: str = "") -> list[Row]:
        found = []
        for name, row in sorted(self._load(table).items()):
            own = name.split("|")[0]
            if (part and own != safe_key(part)) or (since and own < since) or (until and own > until):
                continue
            found.append(row)
        return found


class AzureTables:
    def __init__(self, account: str, credential: Any) -> None:
        from azure.data.tables import TableServiceClient

        self._service = TableServiceClient(
            endpoint=f"https://{account}.table.core.windows.net", credential=credential
        )

    @staticmethod
    def _unpack(entity: Any) -> Row:
        text = "".join(entity[name] for name in sorted(k for k in entity if k.startswith("data")))
        return json.loads(text)

    def get(self, table: str, part: str, key: str) -> Row | None:
        from azure.core.exceptions import ResourceNotFoundError

        try:
            return self._unpack(
                self._service.get_table_client(table).get_entity(safe_key(part), safe_key(key))
            )
        except ResourceNotFoundError:
            return None

    def put(self, table: str, part: str, key: str, row: Row) -> None:
        from azure.data.tables import UpdateMode

        text = json.dumps(row, ensure_ascii=False)
        entity = {"PartitionKey": safe_key(part), "RowKey": safe_key(key)}
        for number, start in enumerate(range(0, len(text), PIECE)):
            entity[f"data{number:02d}"] = text[start : start + PIECE]
        self._service.get_table_client(table).upsert_entity(entity, UpdateMode.REPLACE)

    def delete(self, table: str, part: str, key: str) -> None:
        self._service.get_table_client(table).delete_entity(safe_key(part), safe_key(key))

    def rows(self, table: str, part: str = "", since: str = "", until: str = "") -> list[Row]:
        tests, values = [], {}
        for name, sign, value in (("part", "eq", part), ("since", "ge", since), ("until", "le", until)):
            if value:
                tests.append(f"PartitionKey {sign} @{name}")
                values[name] = safe_key(value)
        client = self._service.get_table_client(table)
        if tests:
            found = client.query_entities(" and ".join(tests), parameters=values)
        else:
            found = client.list_entities()
        return [self._unpack(entity) for entity in found]
