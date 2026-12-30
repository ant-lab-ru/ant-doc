from itertools import combinations

import pytest
from ant_doc.cli import main
from measuring import INSTRUMENT_ERROR, Box, MeasuredSheet
from schemes import draw, random_scheme, write_description

MIN_DISTANCE_BETWEEN_LINES = 3
MIN_DISTANCE_BETWEEN_SYMBOLS = 2
RANDOM_SCHEMES = range(60)


def link_lines(sheet) -> list:
    title_block = Box(sheet.width - 191, sheet.height - 61, sheet.width, sheet.height)
    return [line for line in sheet.lines if not title_block.contains(line.x0, line.y0)]


def blocks(sheet) -> list:
    field = Box(20.5, 19.5, sheet.width - 5.5, sheet.height - 5.5)
    title_block = Box(sheet.width - 191, sheet.height - 61, sheet.width, sheet.height)
    return [box for box in sheet.boxes if field.contains(box.x0, box.y0) and field.contains(box.x1, box.y1)
            and not title_block.contains(box.x0, box.y0)]


def distances_between_parallel_lines(sheet) -> list[float]:
    found = []
    for first, second in combinations(link_lines(sheet), 2):
        if first.horizontal and second.horizontal:
            overlap = min(first.x1, second.x1) - max(first.x0, second.x0)
            distance = abs(first.y0 - second.y0)
        elif first.vertical and second.vertical:
            overlap = min(first.y1, second.y1) - max(first.y0, second.y0)
            distance = abs(first.x0 - second.x0)
        else:
            continue
        if overlap > INSTRUMENT_ERROR:
            found.append(distance)
    return found


def test_link_line_width(scheme):
    assert link_lines(scheme)
    assert all(0.2 <= line.width <= 1.0 for line in link_lines(scheme))


def test_link_line_width_is_the_recommended_one(scheme):
    assert all(0.3 - INSTRUMENT_ERROR <= line.width <= 0.4 for line in link_lines(scheme))


def test_links_are_horizontal_and_vertical(scheme):
    assert all(line.horizontal or line.vertical for line in link_lines(scheme))


def test_distance_between_parallel_links(scheme):
    assert min(distances_between_parallel_lines(scheme)) >= MIN_DISTANCE_BETWEEN_LINES - INSTRUMENT_ERROR


def test_distance_between_blocks(scheme):
    gaps = [first.gap_to(second) for first, second in combinations(blocks(scheme), 2)]
    assert min(gaps) >= MIN_DISTANCE_BETWEEN_SYMBOLS


@pytest.mark.parametrize("seed", RANDOM_SCHEMES)
def test_random_scheme_complies_or_is_refused(tmp_path, seed, capsys):
    path = write_description(tmp_path, random_scheme(seed))
    if main([str(path)]) != 0:
        assert "линии связей сливаются или идут ближе 3 мм" in capsys.readouterr().err
        assert not list(path.parent.glob("*.pdf"))
        return
    [pdf] = path.parent.glob("*.pdf")
    sheet = MeasuredSheet(pdf)
    assert all(distance >= MIN_DISTANCE_BETWEEN_LINES - INSTRUMENT_ERROR
               for distance in distances_between_parallel_lines(sheet))
    assert not any(is_crossed_by_link(sheet, block) for block in blocks(sheet))


def is_crossed_by_link(sheet, block: Box) -> bool:
    inside = Box(block.x0 + 0.5, block.y0 + 0.5, block.x1 - 0.5, block.y1 - 0.5)
    return any(line.x0 < inside.x1 and line.x1 > inside.x0 and line.y0 < inside.y1 and line.y1 > inside.y0
               for line in link_lines(sheet))


def test_links_do_not_cross_blocks(scheme):
    assert not any(is_crossed_by_link(scheme, block) for block in blocks(scheme))


def test_scheme_code_and_name(tmp_path):
    sheet = draw(tmp_path)
    text = sheet.text_in(Box(0, 0, sheet.width, sheet.height))
    assert "Схема электрическая структурная" in text and "АБВГ.000000.001 Э1" in text
