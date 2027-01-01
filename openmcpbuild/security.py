"""Persistent credential encryption for local installations."""
import os
from cryptography.fernet import Fernet

from .config import settings


def get_fernet() -> Fernet:
    if settings.ENCRYPTION_KEY:
        return Fernet(settings.ENCRYPTION_KEY.encode())
    if not settings.DATABASE_URL.startswith("sqlite") or settings.database_path.name == ":memory:":
        raise ValueError("Set ENCRYPTION_KEY to save credentials with this database.")
    key_path = settings.database_path.parent / "encryption.key"
    key_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        descriptor = os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        pass
    else:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(Fernet.generate_key())
    return Fernet(key_path.read_bytes())
