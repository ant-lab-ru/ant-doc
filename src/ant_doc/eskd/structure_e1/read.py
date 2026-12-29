from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from ...yaml_file import DescriptionError, read_yaml
from .draw import BOTH, FORWARD, NONE

BLOCKS = "Блоки"
LINKS = "Связи"
GRID = "Сетка"
EMPTY = "."

NAME = "Наименование"
TYPE = "Тип"
BLOCK_KEYS = (NAME, TYPE)

FROM = "От"
TO = "К"
LABEL = "Подпись"
ARROWS = "Стрелки"
LINK_KEYS = (FROM, TO, LABEL, ARROWS)

ARROW_KINDS = {"Вперёд": FORWARD, "В обе стороны": BOTH, "Нет": NONE}


@dataclass
class Block:
    code: str
    name: str
    type: str = ""

    @property
    def lines(self) -> list:
        return [self.name] + ([self.type] if self.type else [])


@dataclass
class Link:
    source: str
    target: str
    label: str = ""
    arrows: str = FORWARD


@dataclass
class Description:
    blocks: list
    links: list
    grid: list = field(default_factory=list)


def load(path: Path) -> Description:
    data = read_yaml(path)
    expected = (BLOCKS, LINKS, GRID)
    if not isinstance(data, dict):
        raise DescriptionError([f"на верхнем уровне ожидаются разделы {', '.join(expected)}"])
    errors = [f"неизвестный раздел «{key}»" for key in data if key not in expected]
    errors += [f"нет раздела «{section}»" for section in expected if section not in data]
    if errors:
        raise DescriptionError(errors)

    blocks, codes = _blocks(data[BLOCKS], errors)
    links = _links(data[LINKS], codes, errors)
    grid = _grid(data[GRID], codes, errors)
    lonely = [block.code for block in blocks
              if not any(block.code in (link.source, link.target) for link in links)]
    if lonely and not errors:
        errors.append(f"{BLOCKS}: нет связей у блоков: {', '.join(lonely)}")
    if errors:
        raise DescriptionError(errors)
    return Description(blocks, links, grid)


def _blocks(section, errors: list) -> tuple:
    if not isinstance(section, dict) or not section:
        raise DescriptionError([f"{BLOCKS}: ожидается непустой словарь «код: наименование» или "
                           f"«код: {{{NAME}, {TYPE}}}»"])
    blocks, codes = [], []
    for key, value in section.items():
        code = str(key).strip()
        where = f"{BLOCKS}, блок «{code}»"
        if not code:
            errors.append(f"{BLOCKS}: пустой код блока")
            continue
        codes.append(code)
        if isinstance(value, dict):
            problems = [f"{where}: неизвестный ключ «{name}»" for name in value if name not in BLOCK_KEYS]
            if NAME not in value:
                problems.append(f"{where}: нет ключа «{NAME}»")
            problems += [f"{where}: «{name}» пустое" for name in BLOCK_KEYS
                         if name in value and not _text(value[name])]
            if problems:
                errors.extend(problems)
                continue
            blocks.append(Block(code, _text(value[NAME]), _text(value.get(TYPE))))
            continue
        if isinstance(value, list) or not _text(value):
            errors.append(f"{where}: ожидается наименование строкой или словарь с ключами "
                          f"{NAME} и необязательным {TYPE}")
            continue
        blocks.append(Block(code, _text(value)))
    return blocks, codes


def _links(section, codes: list, errors: list) -> list:
    if not isinstance(section, list) or not section:
        errors.append(f"{LINKS}: ожидается непустой список связей с ключами {FROM} и {TO}")
        return []
    links, seen = [], {}
    for number, item in enumerate(section, 1):
        where = f"{LINKS}, связь {number}"
        if not isinstance(item, dict):
            errors.append(f"{where}: ожидается словарь с ключами {FROM}, {TO} и необязательными "
                          f"{LABEL}, {ARROWS}")
            continue
        problems = [f"{where}: неизвестный ключ «{key}»" for key in item if key not in LINK_KEYS]
        problems += [f"{where}: нет ключа «{key}»" for key in (FROM, TO) if key not in item]
        problems += [f"{where}: «{key}» пустое" for key in LINK_KEYS
                     if key in item and not _text(item[key])]
        if problems:
            errors.extend(problems)
            continue
        source, target = _text(item[FROM]), _text(item[TO])
        unknown = [code for code in (source, target) if code not in codes]
        if unknown:
            errors.append(f"{where}: нет такого блока: {', '.join(unknown)}")
            continue
        if source == target:
            errors.append(f"{where}: связь блока «{source}» с самим собой")
            continue
        arrows = _text(item.get(ARROWS))
        if arrows and arrows not in ARROW_KINDS:
            errors.append(f"{where}: «{ARROWS}» — {', '.join(ARROW_KINDS)}")
            continue
        label = _text(item.get(LABEL))
        pair = (frozenset((source, target)), label)
        if pair in seen:
            errors.append(f"{where}: такая же связь «{source}» и «{target}» уже есть в связи {seen[pair]}")
            continue
        seen[pair] = number
        links.append(Link(source, target, label, ARROW_KINDS[arrows] if arrows else FORWARD))
    return links


def _grid(section, codes: list, errors: list) -> list:
    if not isinstance(section, list) or not section:
        raise DescriptionError([f"{GRID}: ожидается непустой список рядов, ряд — список кодов блоков "
                           f"или «{EMPTY}» у пустой клетки"])
    grid = []
    for number, row in enumerate(section, 1):
        where = f"{GRID}, ряд {number}"
        if not isinstance(row, list) or not row:
            errors.append(f"{where}: ожидается непустой список клеток")
            continue
        cells = []
        for value in row:
            code = _text(value)
            if code == EMPTY:
                cells.append(None)
            elif code in codes:
                cells.append(code)
            else:
                errors.append(f"{where}: нет такого блока: {code}")
                cells.append(None)
        grid.append(cells)
    if not grid:
        return grid
    width = max(len(row) for row in grid)
    grid = [row + [None] * (width - len(row)) for row in grid]
    errors.extend(_shapes(grid, codes))
    return grid


def _shapes(grid: list, codes: list) -> list:
    errors, places = [], {}
    for row, cells in enumerate(grid):
        for column, code in enumerate(cells):
            if code is not None:
                places.setdefault(code, []).append((row, column))
    missing = [code for code in codes if code not in places]
    if missing:
        errors.append(f"{GRID}: не расставлены блоки: {', '.join(missing)}")
    for code, cells in places.items():
        rows = [row for row, _ in cells]
        columns = [column for _, column in cells]
        area = (max(rows) - min(rows) + 1) * (max(columns) - min(columns) + 1)
        if area != len(cells):
            errors.append(f"{GRID}: клетки блока «{code}» не образуют прямоугольник")
    return errors


def _text(value) -> str:
    return "" if value is None or isinstance(value, (dict, list)) else str(value).strip()
