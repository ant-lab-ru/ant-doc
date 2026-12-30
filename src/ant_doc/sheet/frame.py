from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..font import CAPTION_SIZE, DESIGNATION_SIZE, NAME_SIZE, TEXT_SIZE, Font
from ..geometry import THICK, THIN, Sheet

FORMATS = {"А4": (210, 297), "А3": (420, 297), "А2": (594, 420), "А1": (841, 594), "А0": (1189, 841)}
SHEET_ORDER = ("А4", "А3", "А2", "А1")
STAMP_W = 185
FIRST_USE_TOP_ABOVE_FRAME_BOTTOM = 287
STAMP_H = {"1": 55, "2": 40, "2а": 15}

SIGNATURES = (
    ("Разраб.", "developer"),
    ("Пров.", "checker"),
    ("Т. контр.", "tech_control"),
    ("", "extra"),
    ("Н. контр.", "norm_control"),
    ("Утв.", "approver"),
)
FORM1_ONLY = ("extra",)
SPACE_BETWEEN_INITIALS = re.compile(r"\b([A-ZА-ЯЁ]\.)\s+(?=[A-ZА-ЯЁ]\.)")


def formats_up_to(limit: str) -> tuple:
    return SHEET_ORDER[:SHEET_ORDER.index(limit) + 1]


def format_of(width: float, height: float, tolerance: float = 2) -> str:
    for name, (w, h) in FORMATS.items():
        if (abs(w - width) <= tolerance and abs(h - height) <= tolerance) or \
                (abs(h - width) <= tolerance and abs(w - height) <= tolerance):
            return name
    return ""


@dataclass
class Stamp:
    designation: str
    name: str
    doc_name: str = ""
    organization: str = ""
    litera: list = field(default_factory=list)
    signatures: dict = field(default_factory=dict)
    extra_label: str = ""
    first_use: str = ""
    reference_no: str = ""


def draw_frame(sheet: Sheet, font: Font, fmt: str, stamp: Stamp, form: str, sheet_no="", sheets=""):
    w, h = FORMATS[fmt]
    sheet.rect(20, 5, w - 25, h - 10, THICK)

    if form == "1":
        sheet.rect(20, 5, 70, 14, THICK)
        size, _ = font.fit(stamp.designation, 66, NAME_SIZE, min_size=TEXT_SIZE)
        sheet.text(20, 5, 70, 14, stamp.designation, size=size, rotate=180)

    y = h - 5
    for label, height in (("Инв. № подл.", 25), ("Подп. и дата", 35), ("Взам. инв. №", 25),
                          ("Инв. № дубл.", 25), ("Подп. и дата", 35)):
        y -= height
        _strip_cell(sheet, y, height, label, "")

    if form != "2а":
        y = h - 5 - FIRST_USE_TOP_ABOVE_FRAME_BOTTOM
        _strip_cell(sheet, y, 60, "Перв. примен.", stamp.first_use, font)
        _strip_cell(sheet, y + 60, 60, "Справ. №", stamp.reference_no, font)

    ox, oy = w - 5 - STAMP_W, h - 5 - STAMP_H[form]
    {"1": _form1, "2": _form2, "2а": _form2a}[form](sheet, font, ox, oy, stamp, str(sheet_no), str(sheets))

    sheet.text(ox + 70, h - 5, 40, 5, "Копировал", size=CAPTION_SIZE, align="left")
    sheet.text(ox + 135, h - 5, 50, 5, f"Формат {fmt}", size=CAPTION_SIZE, align="left")


def _strip_cell(sheet, y, height, label, value, font=None):
    sheet.rect(8, y, 5, height, THICK)
    sheet.rect(13, y, 7, height, THICK)
    sheet.text(8, y, 5, height, label, size=CAPTION_SIZE, rotate=90)
    if value:
        font.fit(value, height - 2, TEXT_SIZE, min_size=TEXT_SIZE)
        sheet.text(13, y, 7, height, value, size=TEXT_SIZE, rotate=90)


def _changes(sheet, ox, oy, height, header_y, stamp, rows):
    for y in range(5, height, 5):
        if y not in (header_y, header_y + 5):
            sheet.line(ox, oy + y, ox + 65, oy + y, THIN)
    for y in (header_y, header_y + 5):
        sheet.line(ox, oy + y, ox + 65, oy + y, THICK)
    sheet.line(ox + 7, oy, ox + 7, oy + header_y + 5, THICK)
    for x in (17, 40, 55, 65):
        sheet.line(ox + x, oy, ox + x, oy + height, THICK)
    for x, cw, label in ((0, 7, "Изм."), (7, 10, "Лист"), (17, 23, "№ докум."), (40, 15, "Подп."), (55, 10, "Дата")):
        sheet.text(ox + x, oy + header_y, cw, 5, label, size=CAPTION_SIZE)
    y = header_y + 5
    for label, key in rows:
        sheet.text(ox, oy + y, 17, 5, stamp.extra_label if key == "extra" else label,
                   size=CAPTION_SIZE, align="left")
        name = SPACE_BETWEEN_INITIALS.sub(r"\1", stamp.signatures.get(key, ""))
        sheet.text(ox + 17, oy + y, 23, 5, name, size=CAPTION_SIZE, align="left")
        y += 5


def _title(sheet, font, ox, oy, width, stamp):
    sheet.line(ox + 65, oy + 15, ox + 65 + width, oy + 15, THICK)
    font.fit(stamp.designation, width - 4, DESIGNATION_SIZE, min_size=DESIGNATION_SIZE)
    sheet.text(ox + 65, oy, width, 15, stamp.designation, size=DESIGNATION_SIZE)


def _name(sheet, font, x, y, stamp):
    size, lines = font.fit(stamp.name, 66, NAME_SIZE, max_lines=2, min_size=TEXT_SIZE)
    doc_h = 6 if stamp.doc_name else 0
    line_h = min(8, (25 - doc_h) / max(len(lines), 1))
    top = y + (25 - doc_h - line_h * len(lines)) / 2
    for i, line in enumerate(lines):
        sheet.text(x, top + i * line_h, 70, line_h, line, size=size)
    if stamp.doc_name:
        doc_size, _ = font.fit(stamp.doc_name, 66, TEXT_SIZE)
        sheet.text(x, top + line_h * len(lines), 70, doc_h, stamp.doc_name, size=doc_size)


def _litera(sheet, ox, oy, height, stamp):
    for i in (1, 2):
        sheet.line(ox + 135 + 5 * i, oy, ox + 135 + 5 * i, oy + height, THICK)
    for i, value in enumerate(list(stamp.litera)[:3]):
        sheet.text(ox + 135 + 5 * i, oy, 5, height, value, size=CAPTION_SIZE)


def _form1(sheet, font, ox, oy, stamp, sheet_no, sheets):
    sheet.rect(ox, oy, 185, 55, THICK)
    _changes(sheet, ox, oy, 55, 20, stamp, SIGNATURES)
    _title(sheet, font, ox, oy, 120, stamp)
    sheet.line(ox + 65, oy + 40, ox + 185, oy + 40, THICK)
    sheet.line(ox + 135, oy + 15, ox + 135, oy + 55, THICK)
    for y in (20, 35):
        sheet.line(ox + 135, oy + y, ox + 185, oy + y, THICK)
    for x in (150, 167):
        sheet.line(ox + x, oy + 15, ox + x, oy + 35, THICK)
    sheet.line(ox + 155, oy + 35, ox + 155, oy + 40, THICK)
    _litera(sheet, ox, oy + 20, 15, stamp)
    _name(sheet, font, ox + 65, oy + 15, stamp)
    sheet.text(ox + 135, oy + 15, 15, 5, "Лит.", size=CAPTION_SIZE)
    sheet.text(ox + 150, oy + 15, 17, 5, "Масса", size=CAPTION_SIZE)
    sheet.text(ox + 167, oy + 15, 18, 5, "Масштаб", size=CAPTION_SIZE)
    sheet.text(ox + 135, oy + 35, 10, 5, "Лист", size=CAPTION_SIZE, align="left")
    sheet.text(ox + 145, oy + 35, 10, 5, sheet_no, size=CAPTION_SIZE)
    sheet.text(ox + 155, oy + 35, 15, 5, "Листов", size=CAPTION_SIZE, align="left")
    sheet.text(ox + 170, oy + 35, 15, 5, sheets, size=CAPTION_SIZE)
    sheet.text(ox + 135, oy + 40, 50, 15, stamp.organization, size=NAME_SIZE)


def _form2(sheet, font, ox, oy, stamp, sheet_no, sheets):
    sheet.rect(ox, oy, 185, 40, THICK)
    _changes(sheet, ox, oy, 40, 10, stamp, [row for row in SIGNATURES if row[1] not in FORM1_ONLY])
    _title(sheet, font, ox, oy, 120, stamp)
    sheet.line(ox + 135, oy + 15, ox + 135, oy + 40, THICK)
    for y in (20, 25):
        sheet.line(ox + 135, oy + y, ox + 185, oy + y, THICK)
    for x in (150, 165):
        sheet.line(ox + x, oy + 15, ox + x, oy + 25, THICK)
    _litera(sheet, ox, oy + 20, 5, stamp)
    _name(sheet, font, ox + 65, oy + 15, stamp)
    sheet.text(ox + 135, oy + 15, 15, 5, "Лит.", size=CAPTION_SIZE)
    sheet.text(ox + 150, oy + 15, 15, 5, "Лист", size=CAPTION_SIZE)
    sheet.text(ox + 165, oy + 15, 20, 5, "Листов", size=CAPTION_SIZE)
    sheet.text(ox + 150, oy + 20, 15, 5, sheet_no, size=CAPTION_SIZE)
    sheet.text(ox + 165, oy + 20, 20, 5, sheets, size=CAPTION_SIZE)
    sheet.text(ox + 135, oy + 25, 50, 15, stamp.organization, size=NAME_SIZE)


def _form2a(sheet, font, ox, oy, stamp, sheet_no, sheets):
    sheet.rect(ox, oy, 185, 15, THICK)
    _changes(sheet, ox, oy, 15, 10, stamp, [])
    font.fit(stamp.designation, 106, DESIGNATION_SIZE, min_size=DESIGNATION_SIZE)
    sheet.text(ox + 65, oy, 110, 15, stamp.designation, size=DESIGNATION_SIZE)
    sheet.line(ox + 175, oy, ox + 175, oy + 15, THICK)
    sheet.line(ox + 175, oy + 5, ox + 185, oy + 5, THICK)
    sheet.text(ox + 175, oy, 10, 5, "Лист", size=CAPTION_SIZE)
    sheet.text(ox + 175, oy + 5, 10, 10, sheet_no, size=TEXT_SIZE)
