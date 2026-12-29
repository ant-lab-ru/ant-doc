import importlib.util
import unicodedata
from pathlib import Path

import pytest
from ant_doc.cli import main
from ant_doc.documents import recognize
from ant_doc.font import TEXT_SIZE, Font
from ant_doc.geometry import Sheet
from ant_doc.render import write
from measuring import Box, MeasuredSheet
from schemes import EVERY_FEATURE, PROJECT, draw, write_description

FONT_BUILDER = Path(__file__).parents[2] / "tools" / "font" / "build.py"


def test_same_input_same_file(tmp_path):
    path = write_description(tmp_path, EVERY_FEATURE)
    for name in ("1", "2"):
        assert main([str(path), "--out", str(tmp_path / name)]) == 0
    assert (tmp_path / "1" / "Прибор-Э1.pdf").read_bytes() == (tmp_path / "2" / "Прибор-Э1.pdf").read_bytes()


def test_svg_for_readme(tmp_path):
    path = write_description(tmp_path, EVERY_FEATURE)
    assert main([str(path), "--svg"]) == 0
    assert path.with_suffix(".svg").read_text(encoding="utf-8").startswith("<svg")


def test_file_name_from_macos():
    code, document = recognize(Path(unicodedata.normalize("NFD", "Мой-прибор-Э1.yml")))
    assert (code, document.code) == ("Мой-прибор", "Э1")


def test_project_file_is_not_a_document():
    assert recognize(Path("ant-doc.yml")) is None


@pytest.mark.parametrize("text", ["EXTI, WKUP", "SDMMC1, 4 бита", "ГАТУ, УДАР", "TAV, 5 В"])
def test_measured_text_stays_on_one_line(tmp_path, text):
    font = Font()
    sheet = Sheet(100, 50)
    sheet.text(5, 5, font.width(text, TEXT_SIZE), 7, text, size=TEXT_SIZE)
    write([sheet], font, tmp_path / "1.pdf")
    assert MeasuredSheet(tmp_path / "1.pdf").text_rows == 1


def test_free_row_has_its_own_label(tmp_path):
    project = PROJECT.replace("  Утв.:", "  Свободная строка: {Подпись: Нач. отд., Фамилия: Ф. Ф. Фёдоров}\n  Утв.:")
    sheet = draw(tmp_path, project=project)
    row = Box(0, 40, 40, 45).moved(sheet.width - 190, sheet.height - 60)
    assert sheet.text_in(row) == "Нач. отд. Ф. Ф. Фёдоров"


def test_designation_without_space(tmp_path):
    sheet = draw(tmp_path, project=PROJECT.replace(
        "Максимальный лист: А1", "Максимальный лист: А1, Пробел перед кодом документа: нет"))
    assert "АБВГ.000000.001Э1" in sheet.text_in(Box(0, 0, sheet.width, sheet.height))


def test_font_is_built_from_source(tmp_path):
    spec = importlib.util.spec_from_file_location("font_build", FONT_BUILDER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.build(tmp_path / "font.ttf")
    assert (tmp_path / "font.ttf").read_bytes() == module.TARGET.read_bytes()
