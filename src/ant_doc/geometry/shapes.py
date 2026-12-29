from __future__ import annotations

import math
from dataclasses import dataclass, field

from ..font import TEXT_SIZE

THICK = 0.7
THIN = 0.3

ARROW_LENGTH = 3.5
ARROW_WIDTH = 1.6


@dataclass
class Line:
    x1: float
    y1: float
    x2: float
    y2: float
    width: float = THIN
    arrow_at_end: bool = False
    arrow_at_start: bool = False


@dataclass
class Rect:
    x: float
    y: float
    w: float
    h: float
    width: float = THIN
    fill: str = ""


@dataclass
class Arc:
    cx: float
    cy: float
    r: float
    start: float
    end: float
    width: float = THIN

    def beziers(self) -> list:
        parts = max(1, math.ceil(abs(self.end - self.start) / 90))
        sweep = math.radians(self.end - self.start) / parts
        k = 4 / 3 * math.tan(sweep / 4)
        curves = []
        for i in range(parts):
            a0 = math.radians(self.start) + sweep * i
            a1 = a0 + sweep
            p0 = (self.cx + self.r * math.cos(a0), self.cy + self.r * math.sin(a0))
            p3 = (self.cx + self.r * math.cos(a1), self.cy + self.r * math.sin(a1))
            c1 = (p0[0] - k * self.r * math.sin(a0), p0[1] + k * self.r * math.cos(a0))
            c2 = (p3[0] + k * self.r * math.sin(a1), p3[1] - k * self.r * math.cos(a1))
            curves.append((p0, c1, c2, p3))
        return curves


@dataclass
class Circle:
    cx: float
    cy: float
    r: float
    width: float = THIN
    fill: bool = False


@dataclass
class Text:
    x: float
    y: float
    w: float
    h: float
    text: str
    size: float = TEXT_SIZE
    align: str = "center"
    rotate: int = 0
    underline: bool = False


@dataclass
class Sheet:
    width: float
    height: float
    items: list = field(default_factory=list)

    def line(self, x1, y1, x2, y2, width=THIN, arrow_at_end=False, arrow_at_start=False):
        self.items.append(Line(x1, y1, x2, y2, width, arrow_at_end, arrow_at_start))

    def rect(self, x, y, w, h, width=THIN):
        self.items.append(Rect(x, y, w, h, width))

    def fill(self, x, y, w, h, color):
        self.items.append(Rect(x, y, w, h, 0, color))

    def arc(self, cx, cy, r, start, end, width=THIN):
        self.items.append(Arc(cx, cy, r, start, end, width))

    def circle(self, cx, cy, r, width=THIN, fill=False):
        self.items.append(Circle(cx, cy, r, width, fill))

    def text(self, x, y, w, h, text, **kw):
        if text:
            self.items.append(Text(x, y, w, h, str(text), **kw))
