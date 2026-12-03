# -*- coding: utf-8 -*-
"""Object storage abstraction: local filesystem (dev/tests) or MinIO/S3 (production)."""
from __future__ import annotations

import threading
from pathlib import Path, PurePosixPath

from app.core.config import get_settings

_settings = get_settings()


class StorageBackend:
    def save_bytes(self, key: str, data: bytes) -> str:  # pragma: no cover - interface
        raise NotImplementedError

    def read_bytes(self, key: str) -> bytes:  # pragma: no cover - interface
        raise NotImplementedError

    def exists(self, key: str) -> bool:  # pragma: no cover - interface
        raise NotImplementedError

    def delete(self, key: str) -> None:  # pragma: no cover - interface
        raise NotImplementedError


def _safe_key(key: str) -> str:
    pure = PurePosixPath(key.replace("\\", "/"))
    if pure.is_absolute() or ".." in pure.parts:
        raise ValueError(f"invalid storage key: {key}")
    return pure.as_posix()


class LocalStorage(StorageBackend):
    def __init__(self, root: str) -> None:
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        path = (self.root / _safe_key(key)).resolve()
        if not str(path).startswith(str(self.root)):
            raise ValueError("storage key escapes root")
        return path

    def save_bytes(self, key: str, data: bytes) -> str:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return key

    def read_bytes(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def exists(self, key: str) -> bool:
        return self._path(key).exists()

    def delete(self, key: str) -> None:
        path = self._path(key)
        if path.exists():
            path.unlink()

    def local_path(self, key: str) -> Path:
        return self._path(key)


class S3Storage(StorageBackend):
    def __init__(self) -> None:
        import boto3
        from botocore.client import Config

        scheme = "https" if _settings.s3_secure else "http"
        self.bucket = _settings.s3_bucket
        self.client = boto3.client(
            "s3",
            endpoint_url=f"{scheme}://{_settings.s3_endpoint}",
            aws_access_key_id=_settings.s3_access_key,
            aws_secret_access_key=_settings.s3_secret_key,
            config=Config(signature_version="s3v4"),
            region_name="us-east-1",
        )
        self._ensure_bucket()

    def _ensure_bucket(self) -> None:
        from botocore.exceptions import ClientError

        try:
            self.client.head_bucket(Bucket=self.bucket)
        except ClientError:
            self.client.create_bucket(Bucket=self.bucket)

    def save_bytes(self, key: str, data: bytes) -> str:
        self.client.put_object(Bucket=self.bucket, Key=_safe_key(key), Body=data)
        return key

    def read_bytes(self, key: str) -> bytes:
        obj = self.client.get_object(Bucket=self.bucket, Key=_safe_key(key))
        return obj["Body"].read()

    def exists(self, key: str) -> bool:
        from botocore.exceptions import ClientError

        try:
            self.client.head_object(Bucket=self.bucket, Key=_safe_key(key))
            return True
        except ClientError:
            return False

    def delete(self, key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=_safe_key(key))


_backend: StorageBackend | None = None
_lock = threading.Lock()


def get_storage_backend() -> StorageBackend:
    global _backend
    if _backend is None:
        with _lock:
            if _backend is None:
                if _settings.storage_backend.lower() == "minio":
                    _backend = S3Storage()
                else:
                    _backend = LocalStorage(_settings.storage_local_root)
    return _backend


def reset_storage_backend() -> None:
    """Testing helper."""
    global _backend
    _backend = None
