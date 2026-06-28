"""
IndustrialBrain AI — Utility Helpers
"""

from __future__ import annotations

import hashlib
import json
import mimetypes
import re
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional


# ── File Utilities ────────────────────────────────────────────────────────────

def get_file_extension(filename: str) -> str:
    return Path(filename).suffix.lower().lstrip(".")


def get_mime_type(filename: str) -> str:
    mime, _ = mimetypes.guess_type(filename)
    return mime or "application/octet-stream"


def file_hash(file_path: str) -> str:
    """Return SHA-256 hash of a file."""
    sha = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha.update(chunk)
    return sha.hexdigest()


def human_readable_size(size_bytes: int) -> str:
    """Convert bytes to human-readable string."""
    for unit in ["B", "KB", "MB", "GB"]:
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} TB"


# ── Text Utilities ────────────────────────────────────────────────────────────

def clean_text(text: str) -> str:
    """Remove noise characters from extracted text."""
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"[^\x20-\x7E\n]", "", text)
    return text.strip()


def truncate_text(text: str, max_length: int = 200) -> str:
    """Truncate text to max_length with ellipsis."""
    if len(text) <= max_length:
        return text
    return text[:max_length].rsplit(" ", 1)[0] + " …"


def extract_dates(text: str) -> List[str]:
    """Extract date-like strings from text."""
    patterns = [
        r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b",
        r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{1,2},? \d{4}\b",
        r"\b\d{4}-\d{2}-\d{2}\b",
    ]
    dates = []
    for p in patterns:
        dates.extend(re.findall(p, text, re.IGNORECASE))
    return list(set(dates))


def extract_equipment_ids(text: str) -> List[str]:
    """Heuristic extraction of equipment ID patterns."""
    patterns = [
        r"\b[A-Z]{1,4}-?\d{2,6}\b",         # e.g. P101, HX-202
        r"\b(?:Pump|Tank|Boiler|Valve|HX|CV|PV|FV|LV|TIC)\s*[-_]?\s*\d+\b",
    ]
    ids = []
    for p in patterns:
        ids.extend(re.findall(p, text, re.IGNORECASE))
    return list({i.upper().replace(" ", "") for i in ids})


# ── JSON / Dict Utilities ─────────────────────────────────────────────────────

def safe_json_loads(s: str, default: Any = None) -> Any:
    """Parse JSON string without raising exceptions."""
    try:
        return json.loads(s)
    except (json.JSONDecodeError, TypeError):
        return default


def flatten_dict(d: Dict, parent_key: str = "", sep: str = ".") -> Dict:
    """Flatten a nested dictionary."""
    items: List = []
    for k, v in d.items():
        new_key = f"{parent_key}{sep}{k}" if parent_key else k
        if isinstance(v, dict):
            items.extend(flatten_dict(v, new_key, sep).items())
        else:
            items.append((new_key, v))
    return dict(items)


# ── ID Utilities ──────────────────────────────────────────────────────────────

def generate_id() -> str:
    return str(uuid.uuid4())


def short_id(length: int = 8) -> str:
    return uuid.uuid4().hex[:length].upper()


# ── Time Utilities ────────────────────────────────────────────────────────────

def now_iso() -> str:
    return datetime.utcnow().isoformat() + "Z"


def format_datetime(dt: Optional[datetime]) -> Optional[str]:
    if dt is None:
        return None
    return dt.strftime("%Y-%m-%d %H:%M:%S")
