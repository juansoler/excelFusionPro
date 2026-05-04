import os
import re
import unicodedata

from app.config.constants import ABBREVIATION_MAP


def remove_accents(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def normalize_column_name(name: str) -> str:
    name = str(name)
    name = name.lower().strip()
    name = remove_accents(name)
    name = re.sub(r"[^a-z0-9\s_]", "", name)
    name = re.sub(r"\s+", "_", name)
    name = name.strip("_")
    if name in ABBREVIATION_MAP:
        name = ABBREVIATION_MAP[name]
    return name


def clean_text(text: str) -> str:
    text = str(text).strip()
    text = re.sub(r"\s+", " ", text)
    return text


def slugify(text: str) -> str:
    text = remove_accents(str(text)).lower().strip()
    text = re.sub(r"[^a-z0-9\s-]", "", text)
    text = re.sub(r"[\s]+", "-", text)
    text = re.sub(r"-+", "-", text)
    return text.strip("-")


def truncate(text: str, max_len: int) -> str:
    text = str(text)
    if len(text) <= max_len:
        return text
    return text[: max_len - 3] + "..."


def safe_filename(filename: str) -> str:
    name = str(filename)
    name = name.replace("\\", "_").replace("/", "_")
    forbidden = '<>:"|?*'
    for ch in forbidden:
        name = name.replace(ch, "_")
    name = name.rstrip(". ")
    if not name:
        name = "untitled"
    if len(name) > 200:
        base, ext = os.path.splitext(name) if "." in name else (name, "")
        name = base[: 200 - len(ext)] + ext
    return name

