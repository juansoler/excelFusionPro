import hashlib
import os
from pathlib import Path


def get_file_hash(filepath: str) -> str:
    hasher = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def get_file_size_mb(filepath: str) -> float:
    return os.path.getsize(filepath) / (1024 * 1024)


def is_file_readable(filepath: str) -> bool:
    try:
        with open(filepath, "rb") as f:
            f.read(1)
        return True
    except (OSError, PermissionError):
        return False


def detect_duplicates(file_list: list) -> list:
    seen = {}
    duplicates = []
    for fpath in file_list:
        try:
            fhash = get_file_hash(fpath)
        except OSError:
            continue
        if fhash in seen:
            duplicates.append((fpath, seen[fhash]))
        else:
            seen[fhash] = fpath
    return duplicates


def ensure_unique_filename(filepath: str) -> str:
    p = Path(filepath)
    if not p.exists():
        return str(p)
    stem = p.stem
    suffix = p.suffix
    counter = 1
    while True:
        new_name = f"{stem} ({counter}){suffix}"
        new_path = p.with_name(new_name)
        if not new_path.exists():
            return str(new_path)
        counter += 1


def sanitize_path(filepath: str) -> Path:
    p = Path(filepath).resolve()
    return p
