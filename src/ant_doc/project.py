from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .sheet import SHEET_ORDER, Stamp
from .yaml_file import DescriptionError, read_yaml

FILE_NAME = "ant-doc.yml"
DOCS_FOLDER = "docs"

STAMP, ITEMS, OPTIONS = "Основная надпись", "Изделия", "Параметры"
ORGANIZATION, LITERA, EXTRA = "Организация", "Литера", "Свободная строка"
EXTRA_LABEL, EXTRA_NAME = "Подпись", "Фамилия"
SIGNERS = {"Разраб.": "developer", "Пров.": "checker", "Т. контр.": "tech_control",
           "Н. контр.": "norm_control", "Утв.": "approver"}
DESIGNATION, NAME, FIRST_USE = "Обозначение", "Наименование", "Первичное применение"
MAX_SHEET, SPACE = "Максимальный лист", "Пробел перед кодом документа"
YES_NO = {"да": True, "нет": False}
LATIN_A, CYRILLIC_A = "\N{LATIN CAPITAL LETTER A}", "\N{CYRILLIC CAPITAL LETTER A}"


@dataclass
class Item:
    designation: str = ""
    name: str = ""
    first_use: str = ""


@dataclass
class Project:
    organization: str = ""
    litera: str = ""
    signatures: dict = field(default_factory=dict)
    extra_label: str = ""
    items: dict[str, Item] = field(default_factory=dict)
    max_sheet: str = "А3"
    space: bool = True

    def file_stem(self, code: str, doc_code: str) -> str:
        designation = self.items.get(code, Item()).designation
        return f"{designation}{self._separator}{doc_code} {code}" if designation else f"{code}-{doc_code}"

    @property
    def _separator(self) -> str:
        return " " if self.space else ""

    def stamp(self, code: str, doc_code: str, doc_name: str) -> Stamp:
        item = self.items.get(code, Item())
        item_designation = item.designation or code
        return Stamp(designation=item_designation + self._separator + doc_code, name=item.name, doc_name=doc_name,
                     organization=self.organization, litera=[self.litera] if self.litera else [],
                     signatures=self.signatures, extra_label=self.extra_label, first_use=item.first_use)


def is_in_docs(path: Path) -> bool:
    for folder in path.resolve().parents:
        if folder.name == DOCS_FOLDER:
            return True
        if (folder / ".git").exists():
            break
    return False


def find(start: Path) -> Project:
    return load(*reversed(_files_from(start)))


def _files_from(start: Path) -> list:
    files = []
    for folder in [start, *start.parents]:
        path = folder / DOCS_FOLDER / FILE_NAME
        if path.is_file():
            files.append(path)
        if (folder / ".git").exists() and not _is_submodule(folder):
            break
    return files


def _is_submodule(folder: Path) -> bool:
    link = folder / ".git"
    if not link.is_file():
        return False
    git_folder = Path(link.read_text(encoding="utf-8").removeprefix("gitdir:").strip())
    return "modules" in git_folder.parts and git_folder.parent.name != "worktrees"


def load(*paths: Path) -> Project:
    data, errors = {}, []
    for path in paths:
        try:
            level = read_yaml(path)
            _project(level)
            data = _override(data, level)
        except DescriptionError as error:
            errors += [f"{path}: {text}" for text in error.errors]
    if errors:
        raise DescriptionError(errors)
    return _project(data)


def _override(upper, nearer):
    if not isinstance(upper, dict):
        return nearer
    if nearer is None:
        return upper
    return {**upper, **{key: _override(upper.get(key), value) for key, value in nearer.items()}}


def _project(content) -> Project:
    errors = []
    data = _section(content, "", (STAMP, ITEMS, OPTIONS), errors)
    stamp = _section(data.get(STAMP), STAMP, (ORGANIZATION, LITERA, EXTRA, *SIGNERS), errors)
    extra = _section(stamp.get(EXTRA), f"{STAMP}, {EXTRA}", (EXTRA_LABEL, EXTRA_NAME), errors)
    options = _section(data.get(OPTIONS), OPTIONS, (MAX_SHEET, SPACE), errors)
    items = {}
    for code, value in _section(data.get(ITEMS), ITEMS, None, errors).items():
        item = _section(value, f"{ITEMS}, {code}", (DESIGNATION, NAME, FIRST_USE), errors)
        items[str(code)] = Item(_text(item, DESIGNATION, errors), _text(item, NAME, errors),
                                _text(item, FIRST_USE, errors))

    max_sheet = (_text(options, MAX_SHEET, errors) or "А3").replace(LATIN_A, CYRILLIC_A)
    if max_sheet not in SHEET_ORDER:
        errors.append(f"{MAX_SHEET}: «{max_sheet}», ожидается {', '.join(SHEET_ORDER)}")
    space = options.get(SPACE, True)
    space = YES_NO.get(space, space) if isinstance(space, str) else space
    if not isinstance(space, bool):
        errors.append(f"{SPACE}: ожидается да или нет")

    signatures = {key: _text(stamp, label, errors) for label, key in SIGNERS.items()}
    signatures["extra"] = _text(extra, EXTRA_NAME, errors)
    project = Project(_text(stamp, ORGANIZATION, errors), _text(stamp, LITERA, errors), signatures,
                      _text(extra, EXTRA_LABEL, errors), items, max_sheet, space)
    if errors:
        raise DescriptionError(errors)
    return project


def _section(value, where: str, keys, errors: list) -> dict:
    if value is None:
        return {}
    prefix = f"{where}: " if where else ""
    if not isinstance(value, dict):
        errors.append(f"{prefix}ожидаются пары «ключ: значение»")
        return {}
    if keys is not None:
        errors.extend(f"{prefix}неизвестный ключ «{key}»" for key in value if key not in keys)
    return value


def _text(section: dict, key: str, errors: list) -> str:
    value = section.get(key)
    if isinstance(value, (dict, list)):
        errors.append(f"{key}: ожидается строка")
        return ""
    return "" if value is None else str(value).strip()
