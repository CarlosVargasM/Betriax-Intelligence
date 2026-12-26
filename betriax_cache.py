"""Local copy of the public lists, shared by the queries of the same server for a few hours."""
import hashlib
import os
import tempfile
import threading
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

TTL_SECONDS = 6 * 3600
_locks = {}
_guard = threading.Lock()


def _path(url):
    root = Path(os.environ.get("BETRIAX_CACHE_DIR") or Path(tempfile.gettempdir()) / "betriax-public-lists")
    return root / hashlib.sha256(url.encode()).hexdigest()


def downloaded_at(url):
    """UTC time of the copy in use, or None when the list was not read from the local copy."""
    try:
        return datetime.fromtimestamp(_path(url).stat().st_mtime, timezone.utc).isoformat()
    except OSError:
        return None


def cached(url, download, ttl=TTL_SECONDS):
    """Return the path of a recent copy of url; download(file) writes a new one when it is missing or old."""
    target = _path(url)
    root = target.parent
    root.mkdir(parents=True, exist_ok=True)
    with _guard:
        lock = _locks.setdefault(str(target), threading.Lock())
    with lock:
        if target.exists() and time.time() - target.stat().st_mtime < ttl:
            return target
        with tempfile.NamedTemporaryFile(dir=root, delete=False) as stream:
            temporary = Path(stream.name)
            try:
                download(stream)
            except BaseException:
                stream.close()
                temporary.unlink(missing_ok=True)
                raise
        with open(temporary, "rb") as stream:
            head = stream.read(200).lstrip().lower()
        if not head or head.startswith((b"<!doctype html", b"<html")) or (url.endswith(".zip") and not zipfile.is_zipfile(temporary)):
            temporary.unlink()
            raise ValueError("The source did not return the list")
        os.replace(temporary, target)
        return target
