import math

import pypdfium2
import pytest
from ant_doc.font import Font
from ant_doc.geometry import Sheet
from ant_doc.render import write
from measuring import MM_PER_POINT

PIXELS_PER_MM = 60
SIZES = (2.5, 3.5, 5, 7)
ALL_SIZES = (1.8, 2.5, 3.5, 5, 7, 10, 14, 20, 28, 40)
SHARPNESS = 2 / PIXELS_PER_MM


class Print:
    def __init__(self, folder, text: str, size: float):
        sheet = Sheet(80, 20)
        sheet.text(0, 0, 80, 20, text, size=size)
        write([sheet], Font(), folder / "print.pdf")
        page = pypdfium2.PdfDocument(folder / "print.pdf")[0]
        image = page.render(scale=PIXELS_PER_MM * MM_PER_POINT).to_pil().convert("L")
        width, height = image.size
        pixels = image.load()
        self.rows = [[x for x in range(width) if pixels[x, y] < 128] for y in range(height)]
        inked = [y for y, row in enumerate(self.rows) if row]
        self.top, self.bottom = inked[0], inked[-1]

    @property
    def height(self) -> float:
        return (self.bottom - self.top + 1) / PIXELS_PER_MM

    def runs(self, share_of_height: float) -> list[tuple[int, int]]:
        row = self.rows[round(self.top + (self.bottom - self.top) * share_of_height)]
        starts = [x for x in row if x - 1 not in row]
        ends = [x for x in row if x + 1 not in row]
        return list(zip(starts, ends))

    def gap(self, first: int) -> float:
        runs = self.runs(0.25)
        return (runs[first + 1][0] - runs[first][1] - 1) / PIXELS_PER_MM

    @property
    def slope(self) -> float:
        rise = (self.bottom - self.top) * 0.6
        return math.degrees(math.atan2(rise, self.runs(0.2)[0][0] - self.runs(0.8)[0][0]))

    @property
    def stroke(self) -> float:
        start, end = self.runs(0.25)[0]
        return (end - start + 1) / PIXELS_PER_MM * math.sin(math.radians(self.slope))


@pytest.mark.parametrize("size", SIZES)
def test_capital_height(tmp_path, size):
    assert Print(tmp_path, "Н", size).height == pytest.approx(size, abs=SHARPNESS)


@pytest.mark.parametrize("size", SIZES)
def test_small_letter_height(tmp_path, size):
    assert Print(tmp_path, "н", size).height == pytest.approx(size * 10 / 14, abs=SHARPNESS)


@pytest.mark.parametrize("size", SIZES)
def test_stroke_width_of_type_a(tmp_path, size):
    assert Print(tmp_path, "Н", size).stroke == pytest.approx(size / 14, abs=SHARPNESS)


def test_slope(tmp_path):
    assert Print(tmp_path, "Н", 7).slope == pytest.approx(75, abs=0.5)


@pytest.mark.parametrize("size", SIZES)
def test_gap_between_letters(tmp_path, size):
    assert Print(tmp_path, "НН", size).gap(1) == pytest.approx(size * 2 / 14, abs=SHARPNESS)


@pytest.mark.parametrize("size", SIZES)
def test_gap_between_words(tmp_path, size):
    assert Print(tmp_path, "Н Н", size).gap(1) >= size * 6 / 14 - SHARPNESS


def test_only_standard_sizes_on_the_sheet(scheme):
    font = Font()
    for em_size in scheme.font_sizes:
        assert any(font.em_size(size) == pytest.approx(em_size, abs=0.01) for size in ALL_SIZES)


def test_every_letter_and_digit_exists():
    alphabet = "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ"
    latin = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    assert not Font().missing(alphabet + alphabet.lower() + latin + latin.lower() + "0123456789№«»—±°⌀Ω")
