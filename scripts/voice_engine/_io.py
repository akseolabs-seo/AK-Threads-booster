"""File helpers for the voice engine; every write goes through scripts/_atomic.py.

JSON writes call ``atomic_write_json``.  Text and JSONL writes use the same
contract (backup, temp file, atomic ``os.replace``, prune) built on the
helpers exported by ``_atomic``.
"""

from __future__ import annotations

import json
import os
import shutil
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List

try:  # scripts/ on sys.path (CLI, tests)
    import _atomic  # type: ignore
    from _post_features import tracker_posts  # type: ignore  # noqa: F401
except ModuleNotFoundError:  # imported as scripts.voice_engine
    from scripts import _atomic  # type: ignore
    from scripts._post_features import tracker_posts  # type: ignore  # noqa: F401

atomic_write_json = _atomic.atomic_write_json


def atomic_write_text(path, text: str, *, backup: bool = True, keep: int = 5) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    stamp = _atomic._iso_stamp()
    tmp = target.with_name(f"{target.name}.tmp-{stamp}")
    if backup and target.exists():
        shutil.copy2(target, target.with_name(f"{target.name}.bak-{stamp}"))
    try:
        with tmp.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
            fh.flush()
            try:
                os.fsync(fh.fileno())
            except (AttributeError, OSError):
                pass
        last = None
        for attempt in range(5):
            try:
                os.replace(tmp, target)
                last = None
                break
            except OSError as exc:
                last = exc
                time.sleep(0.2 * (2 ** attempt))
        if last is not None:
            raise RuntimeError(f"atomic rename failed for {target}; existing file untouched") from last
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
    if backup:
        _atomic.prune_backups(target, keep=keep)


def read_text(path) -> str:
    p = Path(path)
    if not p.exists():
        return ""
    try:
        return p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def read_jsonl(path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for line in read_text(path).splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def write_jsonl(path, rows: Iterable[Dict[str, Any]], *, backup: bool = False) -> None:
    body = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    atomic_write_text(path, body, backup=backup)


def append_jsonl(path, row: Dict[str, Any]) -> None:
    """Append-only log written as read + atomic replace (keeps a backup)."""
    existing = read_text(path)
    if existing and not existing.endswith("\n"):
        existing += "\n"
    atomic_write_text(path, existing + json.dumps(row, ensure_ascii=False) + "\n", backup=True)
