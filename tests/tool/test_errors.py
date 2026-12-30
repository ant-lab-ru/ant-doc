import pytest
from ant_doc import project
from ant_doc.cli import main
from ant_doc.font import Font
from ant_doc.geometry import Sheet
from ant_doc.render import write
from ant_doc.render.typst import PossibleFontSubstitution
from schemes import write_description

TWO_BLOCKS = "Блоки: {A: Первый, B: Второй}\nСвязи: [{От: A, К: B}]\nСетка: [[A, B]]"


def errors_of(folder, description, capsys) -> str:
    path = write_description(folder, description)
    assert main([str(path)]) == 1
    assert not list(path.parent.glob("*.pdf"))
    return capsys.readouterr().err


def test_all_errors_are_shown_at_once(tmp_path, capsys):
    broken = "Блоки: {A: Первый, B: Второй}\nСвязи: [{От: A, К: C}, {От: A, К: A}]\nСетка: [[A]]"
    errors = errors_of(tmp_path, broken, capsys)
    assert "нет такого блока: C" in errors and "с самим собой" in errors and "не расставлены блоки: B" in errors


def test_repeated_key_is_an_error(tmp_path, capsys):
    assert "повторяется" in errors_of(tmp_path, TWO_BLOCKS.replace("B: Второй", "A: Второй"), capsys)


def test_too_long_word_is_an_error(tmp_path, capsys):
    assert "шире клетки" in errors_of(tmp_path, TWO_BLOCKS.replace("Первый", "Электроэнцефалографический"), capsys)


def test_merged_links_are_an_error(tmp_path, capsys):
    merged = ("Блоки: {A: Узел, B: Узел, C: Узел}\nСвязи: [{От: B, К: A}, {От: C, К: A}]\n"
              "Сетка: [[A, B, C]]")
    assert "линии связей сливаются" in errors_of(tmp_path, merged, capsys)


def test_description_outside_docs_is_an_error(tmp_path, capsys):
    (tmp_path / ".git").mkdir()
    path = tmp_path / "Прибор-Э1.yml"
    path.write_text(TWO_BLOCKS, encoding="utf-8")
    assert main([str(path)]) == 1
    assert "должно лежать в папке docs" in capsys.readouterr().err


def test_folder_is_searched_only_in_docs(tmp_path):
    inside = write_description(tmp_path / "board", TWO_BLOCKS)
    outside = tmp_path / "Черновик-Э1.yml"
    outside.write_text(TWO_BLOCKS, encoding="utf-8")
    assert main([str(tmp_path), "--svg"]) == 0
    assert inside.with_suffix(".svg").is_file() and not outside.with_suffix(".svg").exists()


def test_unknown_project_key_is_an_error(tmp_path):
    path = tmp_path / project.FILE_NAME
    path.write_text("Изделие: {}\nПараметры: {Максимальный лист: А7}", encoding="utf-8")
    with pytest.raises(project.DescriptionError) as error:
        project.load(path)
    assert len(error.value.errors) == 2


def test_replaced_font_is_an_error(tmp_path):
    font = Font()
    font.family = "Нет такого шрифта"
    sheet = Sheet(100, 50)
    sheet.text(5, 5, 50, 7, "Текст")
    with pytest.raises(PossibleFontSubstitution):
        write([sheet], font, tmp_path / "1.pdf")
