import random
from pathlib import Path

from ant_doc.cli import main
from measuring import MeasuredSheet

GRID_FOR_SHEET = {"А4": (1, 2), "А3": (2, 4), "А2": (2, 8), "А1": (2, 12)}

EVERY_FEATURE = """
Блоки:
  МК: {Наименование: Микроконтроллер, Тип: STM32H7A3VGT6}
  ПИТ: {Наименование: Источник питания}
  ДАТ: {Наименование: Датчик температуры, Тип: TMP117}
  ПАМ: {Наименование: Память, Тип: APS6404L}
  РАД: {Наименование: Радиомодуль}
  АНТ: Антенна
Связи:
  - {От: ПИТ, К: МК, Подпись: "3,3 В"}
  - {От: ДАТ, К: МК, Подпись: I2C, Стрелки: В обе стороны}
  - {От: МК, К: ПАМ, Подпись: QSPI, Стрелки: В обе стороны}
  - {От: МК, К: ПАМ, Подпись: Питание}
  - {От: МК, К: РАД, Подпись: SPI}
  - {От: РАД, К: АНТ, Стрелки: Нет}
Сетка:
  - [ПИТ, МК, ПАМ, .]
  - [ДАТ, МК, РАД, АНТ]
"""
BLOCK_NAMES = {"Микроконтроллер": "STM32H7A3VGT6", "Источник питания": "", "Датчик температуры": "TMP117",
               "Память": "APS6404L", "Радиомодуль": "", "Антенна": ""}
ARROWS_INTO_BLOCK = {"Микроконтроллер": 3, "Датчик температуры": 1, "Память": 2, "Радиомодуль": 1}

PROJECT = """
Основная надпись:
  Организация: Завод
  Литера: О
  Разраб.: И. И. Иванов
  Пров.: П. П. Петров
  Т. контр.: С. С. Сидоров
  Н. контр.: К. К. Кузнецов
  Утв.: В. В. Васильев
Изделия:
  Прибор: {Обозначение: АБВГ.000000.001, Наименование: Прибор, Первичное применение: АБВГ.000000.000}
Параметры: {Максимальный лист: А1}
"""


def draw(folder: Path, description: str = EVERY_FEATURE, project: str = PROJECT) -> MeasuredSheet:
    path = write_description(folder, description, project)
    assert main([str(path)]) == 0
    [pdf] = path.parent.glob("*.pdf")
    return MeasuredSheet(pdf)


def write_description(folder: Path, description: str, project: str = PROJECT) -> Path:
    docs = folder / "docs"
    docs.mkdir(parents=True, exist_ok=True)
    (docs / "ant-doc.yml").write_text(project, encoding="utf-8")
    path = docs / "Прибор-Э1.yml"
    path.write_text(description, encoding="utf-8")
    return path


def scheme_for_sheet(sheet_format: str) -> str:
    rows, columns = GRID_FOR_SHEET[sheet_format]
    grid = [[f"Б{row}_{column}" for column in range(columns)] for row in range(rows)]
    links = [(line[i], line[i + 1]) for line in grid for i in range(columns - 1)]
    return _description([code for line in grid for code in line], [(a, b, "") for a, b in links], grid)


def random_scheme(seed: int) -> str:
    dice = random.Random(seed)
    rows, columns = dice.randint(1, 4), dice.randint(2, 4)
    cells = [(row, column) for row in range(rows) for column in range(columns)]
    used = sorted(dice.sample(cells, dice.randint(2, len(cells))))
    codes = {cell: f"Б{number}" for number, cell in enumerate(used)}
    names = list(codes.values())
    pairs = [(name, dice.choice(names[:number])) for number, name in enumerate(names[1:], 1)]
    pairs += [tuple(dice.sample(names, 2)) for _ in range(dice.randint(0, len(names)))]
    grid = [[codes.get((row, column), ".") for column in range(columns)] for row in range(rows)]
    return _description(names, [(a, b, f"С{number}") for number, (a, b) in enumerate(pairs)], grid)


def _description(codes: list, links: list, grid: list) -> str:
    blocks = "".join(f"  {code}: Узел\n" for code in codes)
    lines = "".join(f"  - {{От: {a}, К: {b}{', Подпись: ' + label if label else ''}}}\n" for a, b, label in links)
    rows = "".join(f"  - [{', '.join(row)}]\n" for row in grid)
    return f"Блоки:\n{blocks}Связи:\n{lines}Сетка:\n{rows}"
