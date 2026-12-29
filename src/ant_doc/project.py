from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .sheet import SHEET_ORDER, Stamp
from .yaml_file import DescriptionError, read_yaml

FILE_NAME = "ant-doc.yml"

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

    def stamp(self, code: str, doc_code: str, doc_name: str) -> Stamp:
        item = self.items.get(code, Item())
        item_designation = item.designation or code
        separator = " " if self.space else ""
        return Stamp(designation=item_designation + separator + doc_code, name=item.name, doc_name=doc_name,
                     organization=self.organization, litera=[self.litera] if self.litera else [],
                     signatures=self.signatures, extra_label=self.extra_label, first_use=item.first_use)


def find_nearest(start: Path) -> Project:
    for folder in [start, *start.parents]:
        if (folder / FILE_NAME).is_file():
            return load(folder / FILE_NAME)
        is_repository_root = (folder / ".git").exists()
        if is_repository_root:
            break
    return Project()


def load(path: Path) -> Project:
    errors = []
    data = _section(read_yaml(path), "", (STAMP, ITEMS, OPTIONS), errors)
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
