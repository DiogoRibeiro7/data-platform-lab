"""Storage contracts and local/S3-compatible adapters for platform workflows."""

from data_platform_connectors.object_storage.local import (
    BlobStore,
    LocalBlobStore,
    StorageKeyError,
    StoredObject,
    normalize_key,
)
from data_platform_connectors.object_storage.s3 import S3BlobStore

__all__ = [
    "BlobStore",
    "LocalBlobStore",
    "S3BlobStore",
    "StorageKeyError",
    "StoredObject",
    "normalize_key",
]
