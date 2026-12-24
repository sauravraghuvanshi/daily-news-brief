"""One place to get the files, the tables and the app's Azure identity."""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from ..settings import settings
from .blobs import AzureBlobs, Blobs, LocalBlobs, read_json, write_json
from .tables import AzureTables, LocalTables, Tables

__all__ = ["blobs", "credential", "read_json", "tables", "write_json"]


@lru_cache
def credential() -> Any:
    """The app's managed identity in Azure, or whoever is signed in on a laptop."""
    from azure.identity import AzureCliCredential, ManagedIdentityCredential

    here = settings()
    return ManagedIdentityCredential(client_id=here.client_id) if here.in_azure else AzureCliCredential()


@lru_cache
def blobs() -> Blobs:
    here = settings()
    if here.storage_account:
        return AzureBlobs(here.storage_account, credential())
    return LocalBlobs(here.local_data)


@lru_cache
def tables() -> Tables:
    here = settings()
    if here.storage_account:
        return AzureTables(here.storage_account, credential())
    return LocalTables(here.local_data)
