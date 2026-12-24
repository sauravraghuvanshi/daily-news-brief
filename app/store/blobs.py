"""Files: editions, audio, run results and the profile.

In Azure these are private blobs, reached with the app's identity. On a laptop and in tests they
are ordinary files under .localdata, so the same code runs in both places. Names look like
"editions/2027-01-04/edition.json": the first part is the container.
"""

from __future__ import annotations

import json
import os
import re
import threading
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

LEASE_SECONDS = 60


@dataclass
class Stat:
    size: int
    changed: datetime
    etag: str


class Blobs(Protocol):
    def read(self, name: str) -> bytes | None: ...
    def write(self, name: str, data: bytes, kind: str = "application/octet-stream") -> None: ...
    def stat(self, name: str) -> Stat | None: ...
    def stream(self, name: str, start: int, length: int) -> Iterator[bytes]: ...
    def list(self, prefix: str) -> list[str]: ...
    def delete(self, name: str) -> None: ...
    def lock(self, name: str) -> Any: ...


def read_json(blobs: Blobs, name: str, default: Any = None) -> Any:
    data = blobs.read(name)
    return default if data is None else json.loads(data)


def write_json(blobs: Blobs, name: str, value: Any) -> None:
    blobs.write(name, json.dumps(value, ensure_ascii=False, indent=1).encode(), "application/json")


class LocalBlobs:
    def __init__(self, root: Path) -> None:
        self.root = root

    def _path(self, name: str) -> Path:
        # Checked as text. Asking the disk can briefly give another answer while a file is replaced.
        if name.startswith(("/", "\\")) or ":" in name or ".." in re.split(r"[/\\]", name):
            raise ValueError("that name leaves the data folder")
        return self.root / name

    def read(self, name: str) -> bytes | None:
        path = self._path(name)
        return path.read_bytes() if path.is_file() else None

    def write(self, name: str, data: bytes, kind: str = "application/octet-stream") -> None:
        path = self._path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_name(f"{path.name}.{uuid.uuid4().hex[:8]}.part")
        part.write_bytes(data)
        for wait in (0.05, 0.2, 0.5, 1.0, 2.0, 0.0):
            try:
                os.replace(part, path)
                return
            except PermissionError:  # on Windows, while something else is reading the old file
                if not wait:
                    raise
                time.sleep(wait)

    def stat(self, name: str) -> Stat | None:
        path = self._path(name)
        if not path.is_file():
            return None
        facts = path.stat()
        changed = datetime.fromtimestamp(facts.st_mtime, UTC)
        return Stat(facts.st_size, changed, f'"{facts.st_mtime_ns:x}-{facts.st_size:x}"')

    def stream(self, name: str, start: int, length: int) -> Iterator[bytes]:
        with self._path(name).open("rb") as file:
            file.seek(start)
            while length > 0 and (chunk := file.read(min(length, 256 * 1024))):
                length -= len(chunk)
                yield chunk

    def list(self, prefix: str) -> list[str]:
        folder = self.root / prefix.split("/")[0]
        names = (p.relative_to(self.root).as_posix() for p in folder.rglob("*") if p.is_file())
        return sorted(n for n in names if n.startswith(prefix) and not n.endswith(".part"))

    def delete(self, name: str) -> None:
        self._path(name).unlink(missing_ok=True)

    @contextmanager
    def lock(self, name: str) -> Iterator[bool]:
        """A lock file that goes stale like an Azure lease does."""
        path = self._path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists() and time.time() - path.stat().st_mtime > LEASE_SECONDS:
            path.unlink(missing_ok=True)
        try:
            os.close(os.open(path, os.O_CREAT | os.O_EXCL))
        except FileExistsError:
            yield False
            return
        done = threading.Event()

        def keep() -> None:
            while not done.wait(LEASE_SECONDS / 3):
                path.touch()

        threading.Thread(target=keep, daemon=True).start()
        try:
            yield True
        finally:
            done.set()
            path.unlink(missing_ok=True)


class AzureBlobs:
    def __init__(self, account: str, credential: Any) -> None:
        from azure.storage.blob import BlobServiceClient

        self._service = BlobServiceClient(f"https://{account}.blob.core.windows.net", credential)

    def _blob(self, name: str) -> Any:
        container, _, rest = name.partition("/")
        return self._service.get_blob_client(container, rest)

    def read(self, name: str) -> bytes | None:
        from azure.core.exceptions import ResourceNotFoundError

        try:
            return self._blob(name).download_blob().readall()
        except ResourceNotFoundError:
            return None

    def write(self, name: str, data: bytes, kind: str = "application/octet-stream") -> None:
        from azure.storage.blob import ContentSettings

        self._blob(name).upload_blob(
            data, overwrite=True, content_settings=ContentSettings(content_type=kind)
        )

    def stat(self, name: str) -> Stat | None:
        from azure.core.exceptions import ResourceNotFoundError

        try:
            facts = self._blob(name).get_blob_properties()
        except ResourceNotFoundError:
            return None
        return Stat(facts.size, facts.last_modified, facts.etag)

    def stream(self, name: str, start: int, length: int) -> Iterator[bytes]:
        yield from self._blob(name).download_blob(offset=start, length=length).chunks()

    def list(self, prefix: str) -> list[str]:
        container, _, rest = prefix.partition("/")
        found = self._service.get_container_client(container).list_blob_names(name_starts_with=rest)
        return sorted(f"{container}/{name}" for name in found)

    def delete(self, name: str) -> None:
        from azure.core.exceptions import ResourceNotFoundError

        try:
            self._blob(name).delete_blob()
        except ResourceNotFoundError:
            pass

    @contextmanager
    def lock(self, name: str) -> Iterator[bool]:
        """Hold a lease. If the app stops, Azure frees it within a minute."""
        from azure.core.exceptions import HttpResponseError

        blob = self._blob(name)
        try:
            blob.upload_blob(b"", overwrite=False)
        except HttpResponseError as error:
            if error.status_code not in (409, 412):  # it exists, or another run holds it
                raise
        try:
            lease = blob.acquire_lease(LEASE_SECONDS)
        except HttpResponseError as error:
            if error.status_code != 409:
                raise
            yield False
            return
        done = threading.Event()

        def keep() -> None:
            while not done.wait(LEASE_SECONDS / 3):
                try:
                    lease.renew()
                except HttpResponseError:
                    return

        threading.Thread(target=keep, daemon=True).start()
        try:
            yield True
        finally:
            done.set()
            try:
                lease.release()
            except HttpResponseError:
                pass
