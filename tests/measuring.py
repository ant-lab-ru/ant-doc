from dataclasses import dataclass
from pathlib import Path

import pdfplumber

MM_PER_POINT = 25.4 / 72
INSTRUMENT_ERROR = 0.02


@dataclass(frozen=True)
class Segment:
    x0: float
    y0: float
    x1: float
    y1: float
    width: float

    @property
    def horizontal(self) -> bool:
        return abs(self.y1 - self.y0) <= INSTRUMENT_ERROR

    @property
    def vertical(self) -> bool:
        return abs(self.x1 - self.x0) <= INSTRUMENT_ERROR


@dataclass(frozen=True)
class Box:
    x0: float
    y0: float
    x1: float
    y1: float
    width: float = 0

    def contains(self, x: float, y: float) -> bool:
        return self.x0 < x < self.x1 and self.y0 < y < self.y1

    def moved(self, dx: float, dy: float) -> "Box":
        return Box(self.x0 + dx, self.y0 + dy, self.x1 + dx, self.y1 + dy)

    def sides(self) -> list[Segment]:
        return [Segment(self.x0, self.y0, self.x1, self.y0, self.width),
                Segment(self.x0, self.y1, self.x1, self.y1, self.width),
                Segment(self.x0, self.y0, self.x0, self.y1, self.width),
                Segment(self.x1, self.y0, self.x1, self.y1, self.width)]

    def gap_to(self, other: "Box") -> float:
        dx = max(self.x0 - other.x1, other.x0 - self.x1, 0)
        dy = max(self.y0 - other.y1, other.y0 - self.y1, 0)
        return (dx ** 2 + dy ** 2) ** 0.5


class MeasuredSheet:
    def __init__(self, path: Path):
        with pdfplumber.open(path) as pdf:
            page, = pdf.pages
            self.width, self.height = page.width * MM_PER_POINT, page.height * MM_PER_POINT
            self.boxes = [self._box(item) for item in page.rects if item["stroke"]]
            self.lines = [self._segment(item) for item in page.lines]
            self.arrow_heads = [[(x * MM_PER_POINT, y * MM_PER_POINT) for x, y in item["pts"][:3]]
                                for item in page.curves if item["fill"] and len(set(item["pts"])) == 3]
            self._page = page
            self._chars = page.chars

    @staticmethod
    def _box(item) -> Box:
        return Box(*(item[key] * MM_PER_POINT for key in ("x0", "top", "x1", "bottom", "linewidth")))

    @staticmethod
    def _segment(item) -> Segment:
        return Segment(*(item[key] * MM_PER_POINT for key in ("x0", "top", "x1", "bottom", "linewidth")))

    @property
    def segments(self) -> list[Segment]:
        return self.lines + [side for box in self.boxes for side in box.sides()]

    @property
    def font_sizes(self) -> set[float]:
        lying = [char["width"] for char in self._chars if abs(char["matrix"][0]) < 0.5]
        standing = [char["height"] for char in self._chars if abs(char["matrix"][0]) >= 0.5]
        return {round(size * MM_PER_POINT, 3) for size in lying + standing}

    @property
    def text_rows(self) -> int:
        return len({round(char["top"]) for char in self._chars})

    def text_in(self, box: Box) -> str:
        area = tuple(value / MM_PER_POINT for value in (box.x0, box.y0, box.x1, box.y1))
        return " ".join((self._page.crop(area).extract_text() or "").split())

    def rotated_text_in(self, box: Box) -> list[tuple[str, int]]:
        found = []
        for char in self._chars:
            x = (char["x0"] + char["x1"]) / 2 * MM_PER_POINT
            y = (char["top"] + char["bottom"]) / 2 * MM_PER_POINT
            if box.contains(x, y) and char["text"].strip():
                a, b, *_ = char["matrix"]
                found.append((char["text"], 0 if a > 0.5 else 180 if a < -0.5 else 90 if b > 0 else 270))
        return found

    def is_drawn(self, side: Segment, minimum_width: float = 0) -> bool:
        return not self._gaps(side, minimum_width)

    def _gaps(self, side: Segment, minimum_width: float) -> bool:
        along = (lambda s: (s.x0, s.x1)) if side.horizontal else (lambda s: (s.y0, s.y1))
        across = (lambda s: s.y0) if side.horizontal else (lambda s: s.x0)
        parallel = [s for s in self.segments
                    if s.horizontal == side.horizontal and abs(across(s) - across(side)) <= INSTRUMENT_ERROR
                    and s.width >= minimum_width - INSTRUMENT_ERROR]
        start, end = along(side)
        for low, high in sorted(along(s) for s in parallel):
            if low <= start + INSTRUMENT_ERROR:
                start = max(start, high)
        return start < end - INSTRUMENT_ERROR

    def is_crossed(self, box: Box) -> bool:
        for s in self.segments:
            if s.horizontal and box.y0 + 0.1 < s.y0 < box.y1 - 0.1 and s.x0 < box.x1 - 0.1 and s.x1 > box.x0 + 0.1:
                return True
            if s.vertical and box.x0 + 0.1 < s.x0 < box.x1 - 0.1 and s.y0 < box.y1 - 0.1 and s.y1 > box.y0 + 0.1:
                return True
        return False
