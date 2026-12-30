from __future__ import annotations

import json
import math
import re
from pathlib import Path

import typst

from ..font import Font
from ..geometry import ARROW_LENGTH, ARROW_WIDTH, Arc, Circle, Line, Rect, Text


LONG_NUMBER = re.compile(r"-?\d+\.\d{3,}")


class PossibleFontSubstitution(Exception):
    pass


def write(sheets: list, font: Font, path: Path):
    content, warnings = typst.compile_with_warnings(
        typst_source(sheets, font).encode("utf-8"), format=path.suffix[1:],
        font_paths=[str(font.path.parent)], ignore_system_fonts=True)
    if warnings:
        raise PossibleFontSubstitution("; ".join(warning.message for warning in warnings))
    path.write_bytes(_round_numbers(content) if path.suffix == ".svg" else content)


def _round_numbers(svg: bytes) -> bytes:
    return LONG_NUMBER.sub(lambda number: f"{float(number[0]):.2f}".rstrip("0").rstrip("."),
                           svg.decode("utf-8")).encode("utf-8")


def _mm(value: float) -> str:
    return f"{value:.3f}".rstrip("0").rstrip(".") + "mm"


def typst_source(sheets: list, font: Font) -> str:
    family = json.dumps(font.family, ensure_ascii=False)
    style = "italic" if font.italic else "normal"
    out = [
        "#set document(date: none)",
        f'#set text(font: {family}, style: "{style}", lang: "ru", hyphenate: false, fallback: false)',
        "#set page(margin: 0mm, fill: white)",
    ]
    for sheet in sheets:
        out.append(f"#page(width: {_mm(sheet.width)}, height: {_mm(sheet.height)}, {{")
        out += ["  " + _typst_item(item, font) for item in sheet.items]
        out.append("})")
    return "\n".join(out) + "\n"


def _typst_item(item, font: Font) -> str:
    if isinstance(item, Line):
        heads = _arrow_heads(item)
        cap = "butt" if heads else "square"
        code = (f"place(line(start: ({_mm(item.x1)}, {_mm(item.y1)}), end: ({_mm(item.x2)}, {_mm(item.y2)}), "
                f"stroke: (thickness: {_mm(item.width)}, cap: \"{cap}\")))")
        for head in heads:
            points = ", ".join(f"({_mm(x)}, {_mm(y)})" for x, y in head)
            code += f"; place(polygon(fill: black, stroke: none, {points}))"
        return code
    if isinstance(item, Rect):
        paint = f"fill: rgb(\"{item.fill}\"), stroke: none" if item.fill else f"stroke: {_mm(item.width)}"
        return (f"place(dx: {_mm(item.x)}, dy: {_mm(item.y)}, "
                f"rect(width: {_mm(item.w)}, height: {_mm(item.h)}, {paint}))")
    if isinstance(item, Arc):
        (x0, y0), *_ = item.beziers()[0]
        parts = [f"curve.move(({_mm(x0)}, {_mm(y0)}))"]
        for _, (ax, ay), (bx, by), (ex, ey) in item.beziers():
            parts.append(f"curve.cubic(({_mm(ax)}, {_mm(ay)}), ({_mm(bx)}, {_mm(by)}), ({_mm(ex)}, {_mm(ey)}))")
        return f"place(curve(stroke: (thickness: {_mm(item.width)}, cap: \"butt\"), {', '.join(parts)}))"
    if isinstance(item, Circle):
        paint = "fill: black, stroke: none" if item.fill else f"stroke: {_mm(item.width)}"
        return (f"place(dx: {_mm(item.cx - item.r)}, dy: {_mm(item.cy - item.r)}, "
                f"circle(radius: {_mm(item.r)}, {paint}))")
    if isinstance(item, Text):
        body = f"text(size: {_mm(font.em_size(item.size))}, {json.dumps(item.text, ensure_ascii=False)})"
        if item.underline:
            body = f"underline({body})"
        if item.rotate:
            body = f"rotate({-item.rotate if item.rotate == 90 else item.rotate}deg, reflow: true, {body})"
        inset = "(x: 1mm)" if item.align in ("left", "right") and not item.rotate else "0mm"
        return (f"place(dx: {_mm(item.x)}, dy: {_mm(item.y)}, box(width: {_mm(item.w)}, height: {_mm(item.h)}, "
                f"inset: {inset}, align({item.align} + horizon, {body})))")
    raise TypeError(item)


def _arrow_heads(line: Line) -> list:
    start, end = (line.x1, line.y1), (line.x2, line.y2)
    return ([_arrow_head(start, end)] if line.arrow_at_end else []) + (
        [_arrow_head(end, start)] if line.arrow_at_start else [])


def _arrow_head(tail: tuple, tip: tuple) -> list:
    length = math.dist(tail, tip) or 1
    ux, uy = (tip[0] - tail[0]) / length, (tip[1] - tail[1]) / length
    base_x, base_y = tip[0] - ux * ARROW_LENGTH, tip[1] - uy * ARROW_LENGTH
    side_x, side_y = -uy * ARROW_WIDTH / 2, ux * ARROW_WIDTH / 2
    return [tip, (base_x + side_x, base_y + side_y), (base_x - side_x, base_y - side_y)]
