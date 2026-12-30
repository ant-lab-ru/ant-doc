import pytest
from ant_doc import project

ROOT = """
Основная надпись: {Организация: Завод, Разраб.: И.И. Иванов, Утв.: В.В. Васильев}
Изделия:
  Прибор: {Обозначение: АБВГ.000000.001, Наименование: Прибор}
"""
BOARD = """
Основная надпись: {Разраб.: П.П. Петров}
Изделия:
  Прибор: {Наименование: Прибор измерительный}
  Плата: {Обозначение: АБВГ.000000.002}
"""


@pytest.fixture
def device(tmp_path):
    root = tmp_path / "device"
    (root / ".git").mkdir(parents=True)
    write(root, ROOT)
    return root


def write(folder, text):
    (folder / "docs").mkdir(exist_ok=True)
    (folder / "docs" / project.FILE_NAME).write_text(text, encoding="utf-8")


def nested(parent, name, git_folder):
    folder = parent / name
    (folder / "docs").mkdir(parents=True)
    (folder / ".git").write_text(f"gitdir: {git_folder}\n", encoding="utf-8")
    return folder


def test_settings_come_down_through_submodules(device):
    case = nested(device, "case", "../.git/modules/case")
    board = nested(case, "board", "../../.git/modules/case/modules/board")
    settings = project.find(board / "docs")
    assert settings.organization == "Завод" and settings.items["Прибор"].designation == "АБВГ.000000.001"


def test_settings_outside_docs_are_ignored(device):
    (device / project.FILE_NAME).write_text("Основная надпись: {Организация: Другая}", encoding="utf-8")
    assert project.find(device / "docs").organization == "Завод"


def test_nearest_settings_win_field_by_field(device):
    board = nested(device, "board", "../.git/modules/board")
    write(board, BOARD)
    settings = project.find(board / "docs")
    assert settings.signatures["developer"] == "П.П. Петров" and settings.signatures["approver"] == "В.В. Васильев"
    item = settings.items["Прибор"]
    assert (item.designation, item.name) == ("АБВГ.000000.001", "Прибор измерительный")
    assert settings.items["Плата"].designation == "АБВГ.000000.002"
    assert project.find(device).signatures["developer"] == "И.И. Иванов"


def test_empty_string_clears_inherited_field(device):
    board = nested(device, "board", "../.git/modules/board")
    write(board, "Основная надпись: {Утв.: ''}")
    assert project.find(board).signatures["approver"] == ""


@pytest.mark.parametrize("git_folder", ["/elsewhere/.git/worktrees/copy", "/modules/other/.git/worktrees/copy"])
def test_settings_stop_at_independent_repository(device, git_folder):
    settings = project.find(nested(device, "copy", git_folder))
    assert settings.organization == "" and settings.items == {}


def test_error_names_the_settings_file(device):
    write(device, "Изделие: {}")
    board = nested(device, "board", "../.git/modules/board")
    write(board, "Параметры: {Максимальный лист: А7}")
    with pytest.raises(project.DescriptionError) as error:
        project.find(board)
    assert [str(folder / "docs" / project.FILE_NAME) in text for folder, text in
            zip((device, board), error.value.errors, strict=True)] == [True, True]
