from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .eskd.structure_e1 import build as structure_e1
from .font import Font
from .geometry import Sheet
from .sheet import Stamp


@dataclass(frozen=True)
class Document:
    code: str
    name: str
    build: Callable[[Path, Stamp, Font, str], tuple[list[Sheet], str, Sheet]]


DOCUMENTS = {document.code: document for document in (
    Document("Э1", "Схема электрическая структурная", structure_e1),
)}


def recognize(path: Path):
    name = _undo_macos_decomposition(path.name)
    for suffix in (".yml", ".yaml"):
        for code, document in DOCUMENTS.items():
            tail = f"-{code}{suffix}"
            if name.endswith(tail) and len(name) > len(tail):
                return name[:-len(tail)], document
    return None


def _undo_macos_decomposition(name: str) -> str:
    return unicodedata.normalize("NFC", name)
