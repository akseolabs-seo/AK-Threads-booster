"""Shared helpers for agent-authored, script-validated artefacts: verbatim-quote checks and the
machine-owned blocks in ``brand_voice.md``."""

from __future__ import annotations

import re
from pathlib import Path
from typing import List, Sequence

from . import _io, learn as L

_SPACE_RE = re.compile(r"[ \t 　​﻿]+")
_NL_RUN_RE = re.compile(r"[ \t 　]*\n[\s]*")


def normalize(text: str) -> str:
    """Whitespace normalisation that keeps line breaks: CRLF -> LF, runs of spaces/tabs/full-width
    spaces -> one space, spaces around a line break removed, the number of line breaks preserved."""
    t = str(text).replace("\r\n", "\n").replace("\r", "\n")
    t = _SPACE_RE.sub(" ", t)
    t = _NL_RUN_RE.sub(lambda m: "\n" * m.group().count("\n"), t)
    return t.strip()


def quote_in(quote: str, source: str) -> bool:
    q = normalize(quote)
    return bool(q) and q in normalize(source)


def write_block(data_root, heading: str, start: str, end: str, body_lines: Sequence[str]) -> dict:
    """Replace the machine block under ``## heading`` in brand_voice.md (creating it when absent).
    Everything outside the markers, including the learned block, stays byte-identical.  The file is
    backed up before it is rewritten."""
    info = L.ensure_voice_file(data_root)
    path = L.voice_path(data_root)
    text = _io.read_text(path)
    block = f"{start}\n" + "\n".join(body_lines).rstrip("\n") + f"\n{end}"
    a, b = text.find(start), text.find(end)
    if a >= 0 and b > a:
        new = text[:a] + block + text[b + len(end):]
    else:
        m = re.search(rf"(?m)^##[ \t]+{re.escape(heading)}[ \t]*$", text)
        if m:
            new = text[:m.end()] + f"\n\n{block}\n" + text[m.end():]
        else:
            new = text.rstrip("\n") + f"\n\n## {heading}\n\n{block}\n"
    if new != text:
        _io.atomic_write_text(path, new, backup=True)
    info["path"] = str(path)
    return info


def read_block(data_root, start: str, end: str) -> List[str]:
    text = _io.read_text(L.voice_path(data_root))
    a, b = text.find(start), text.find(end)
    if a < 0 or b < a:
        return []
    return text[a + len(start):b].strip("\n").splitlines()
