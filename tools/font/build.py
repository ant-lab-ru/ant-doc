from __future__ import annotations

import math
import sys
from pathlib import Path

from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

HERE = Path(__file__).parent
SOURCE = HERE / "OpenGostTypeA-Regular.ttf"
TARGET = HERE.parent.parent / "src" / "ant_doc" / "fonts" / "AntDoc-Slanted.ttf"
ANGLE = 75
UPRIGHT_HINTING_TABLES, FONTFORGE_TABLES = ("cvt ",), ("FFTM", "PfEd")
ITALIC_STYLE, REGULAR_SELECTION, ITALIC_SELECTION = 0b10, 0b1000000, 0b1
WINDOWS, UNICODE, ENGLISH = 3, 1, 0x409
FAMILY, FULL, VERSION = "Ant Doc", "Ant Doc Slanted", "0.1"


def build(target: Path):
    font = TTFont(SOURCE, recalcTimestamp=False)
    lean = math.tan(math.radians(90 - ANGLE))
    keep_capitals_centered = -lean * font["OS/2"].sCapHeight / 2
    glyphs, glyf, metrics = font.getGlyphSet(), font["glyf"], font["hmtx"]
    slanted = {}
    for name in font.getGlyphOrder():
        recording, pen = DecomposingRecordingPen(glyphs), TTGlyphPen(None)
        glyphs[name].draw(recording)
        recording.replay(TransformPen(pen, (1, 0, lean, 1, keep_capitals_centered, 0)))
        slanted[name] = pen.glyph()
    for name, glyph in slanted.items():
        glyf[name] = glyph
        glyph.recalcBounds(glyf)
        metrics[name] = (metrics[name][0], getattr(glyph, "xMin", 0))
    for table in (*UPRIGHT_HINTING_TABLES, *FONTFORGE_TABLES):
        del font[table]

    font["post"].italicAngle = ANGLE - 90
    font["hhea"].caretSlopeRise, font["hhea"].caretSlopeRun = 1000, round(1000 * lean)
    font["head"].macStyle |= ITALIC_STYLE
    font["head"].fontRevision = float(VERSION)
    font["OS/2"].fsSelection = font["OS/2"].fsSelection & ~REGULAR_SELECTION | ITALIC_SELECTION
    names = font["name"]
    original, licence, licence_url = (names.getDebugName(number) for number in (0, 13, 14))
    names.names = []
    for number, value in ((0, f"{original.strip()} Slanted to {ANGLE} degrees for ant-doc, 2026."),
                          (1, FAMILY), (2, "Italic"), (3, f"{FULL} {VERSION}"), (4, FULL),
                          (5, f"Version {VERSION}"), (6, "AntDoc-Slanted"),
                          (13, licence), (14, licence_url)):
        names.setName(value, number, WINDOWS, UNICODE, ENGLISH)
    font.save(target)


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else TARGET)
