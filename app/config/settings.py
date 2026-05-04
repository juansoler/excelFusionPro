import json
import os
import sys
import threading
from pathlib import Path


class Settings:
    _instance = None
    _lock = threading.Lock()

    _DEFAULTS = {
        "max_file_size_mb": 500,
        "max_files": 200,
        "max_rows": 500000,
        "auto_detect_headers": True,
        "add_audit_columns": True,
        "preview_rows": 100,
        "language": "es",
        "theme": "light",
        "recent_profiles": [],
        "recent_files": [],
        "last_used_template": None,
    }

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    instance = super().__new__(cls)
                    instance._data = {}
                    instance._loaded = False
                    cls._instance = instance
        return cls._instance

    @property
    def _storage_path(self) -> Path:
        if getattr(sys, "frozen", False):
            base = Path(os.path.dirname(sys.executable))
        else:
            base = Path(__file__).resolve().parent.parent.parent
        return base / "data" / "settings.json"

    def load(self) -> None:
        path = self._storage_path
        if path.exists():
            try:
                with open(path, "r", encoding="utf-8") as f:
                    self._data = json.load(f)
            except (json.JSONDecodeError, OSError):
                self._data = {}
        else:
            self._data = {}
        self._loaded = True

    def save(self) -> None:
        path = self._storage_path
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self._data, f, indent=2, ensure_ascii=False)

    def get(self, key, default=None):
        if not self._loaded:
            self.load()
        if key in self._data:
            return self._data[key]
        if default is not None:
            return default
        return self._DEFAULTS.get(key)

    def set(self, key, value) -> None:
        if not self._loaded:
            self.load()
        self._data[key] = value
        self.save()

    def reset(self) -> None:
        self._data = {}
        self._loaded = True
        self.save()
