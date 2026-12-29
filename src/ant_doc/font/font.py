from __future__ import annotations

import re
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont

from .sizes import CAPTION_SIZE, GOST_SIZES

DEFAULT = Path(__file__).parent.parent / "fonts" / "AntDoc-Slanted.ttf"
ROUNDING_SLACK = 0.01
BREAKING_SPACES = r"[ \t\r\n]+"


class Font:
    def __init__(self, path: Path = DEFAULT):
        tt = TTFont(str(path))
        self.path = Path(path)
        self.family = tt["name"].getDebugName(1)
        self.italic = bool(tt["head"].macStyle & 0b10)
        self._chars = set(tt.getBestCmap())
        self._upm = tt["head"].unitsPerEm
        self._capital_height = self._measure_capital_height(tt)
        self._shaper = hb.Font(hb.Face(Path(path).read_bytes()))
        self._unfitted_texts = []

    def _measure_capital_height(self, tt: TTFont) -> float:
        pen = BoundsPen(tt.getGlyphSet())
        tt.getGlyphSet()[tt.getBestCmap()[ord("Н")]].draw(pen)
        return pen.bounds[3] / self._upm

    def em_size(self, gost_size: float) -> float:
        return gost_size / self._capital_height

    def width(self, text: str, size: float) -> float:
        if not text:
            return 0.0
        return self.em_size(size) * self._kerned_advance(text) / self._upm + ROUNDING_SLACK

    def _kerned_advance(self, text: str) -> float:
        buffer = hb.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        hb.shape(self._shaper, buffer)
        return sum(glyph.x_advance for glyph in buffer.glyph_positions)

    def missing(self, text: str) -> str:
        return "".join(sorted({char for char in text if ord(char) not in self._chars and not char.isspace()}))

    def wrap(self, text: str, width: float, size: float) -> list:
        lines, current = [], ""
        words = [word for word in re.split(BREAKING_SPACES, text) if word]
        for word in (part for w in words for part in self._split_long(w, width, size)):
            candidate = f"{current} {word}" if current else word
            if current and self.width(candidate, size) > width:
                lines.append(current)
                current = word
            else:
                current = candidate
        return lines + [current] if current else lines

    def _split_long(self, word: str, width: float, size: float):
        while len(word) > 1 and self.width(word, size) > width:
            cut = 1
            while cut < len(word) - 1 and self.width(word[:cut + 1], size) <= width:
                cut += 1
            yield word[:cut]
            word = word[cut:]
        yield word

    def fit(self, text: str, width: float, size: float, max_lines: int = 1, min_size: float = CAPTION_SIZE):
        candidates = [s for s in GOST_SIZES if min_size <= s <= size] or [size]
        for candidate in candidates:
            lines = self.wrap(text, width, candidate)
            if len(lines) <= max_lines and all(self.width(line, candidate) <= width for line in lines):
                return candidate, lines
        size = candidates[-1]
        lines = self.wrap(text, width, size)
        self._unfitted_texts.append(text)
        return size, lines[:max_lines - 1] + [" ".join(lines[max_lines - 1:])]

    def take_overflows(self) -> list:
        overflows, self._unfitted_texts = self._unfitted_texts, []
        return overflows
