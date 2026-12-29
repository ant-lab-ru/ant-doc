from collections import Counter
from math import dist

from measuring import Box
from schemes import ARROWS_INTO_BLOCK, BLOCK_NAMES

from gost.test_2_701_2008_schemes import blocks, link_lines

TOUCH = 0.05


def touches(box: Box, x: float, y: float) -> bool:
    on_vertical_side = min(abs(x - box.x0), abs(x - box.x1)) <= TOUCH and box.y0 <= y <= box.y1
    on_horizontal_side = min(abs(y - box.y0), abs(y - box.y1)) <= TOUCH and box.x0 <= x <= box.x1
    return on_vertical_side or on_horizontal_side


def test_every_part_is_a_rectangle(scheme):
    assert len(blocks(scheme)) == len(BLOCK_NAMES)


def test_names_and_types_are_inside_rectangles(scheme):
    expected = sorted(f"{name} {kind}".strip() for name, kind in BLOCK_NAMES.items())
    assert sorted(scheme.text_in(block) for block in blocks(scheme)) == expected


def test_every_rectangle_is_linked(scheme):
    ends = [point for line in link_lines(scheme) for point in ((line.x0, line.y0), (line.x1, line.y1))]
    assert all(any(touches(block, *point) for point in ends) for block in blocks(scheme))


def test_arrows_show_direction(scheme):
    names = {block: next(name for name in BLOCK_NAMES if scheme.text_in(block).startswith(name))
             for block in blocks(scheme)}
    pointed = Counter(names[block] for head in scheme.arrow_heads for block in names
                      if touches(block, *sharp_corner(head)))
    assert pointed == ARROWS_INTO_BLOCK


def sharp_corner(head: list) -> tuple:
    return max(head, key=lambda corner: sum(dist(corner, other) for other in head))
