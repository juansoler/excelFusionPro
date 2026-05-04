import os
import sys
from pathlib import Path


def get_app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(os.path.dirname(sys.executable))
    return Path(__file__).resolve().parent.parent.parent


def get_data_dir() -> Path:
    return get_app_dir() / "data"


def get_profiles_dir() -> Path:
    return get_data_dir() / "profiles"


def get_templates_dir() -> Path:
    return get_data_dir() / "templates"


def get_logs_dir() -> Path:
    return get_data_dir() / "logs"


def get_temp_dir() -> Path:
    p = get_data_dir() / "temp"
    p.mkdir(parents=True, exist_ok=True)
    return p


def ensure_dirs() -> None:
    dirs = [
        get_data_dir(),
        get_profiles_dir(),
        get_templates_dir(),
        get_logs_dir(),
        get_temp_dir(),
    ]
    for d in dirs:
        d.mkdir(parents=True, exist_ok=True)
