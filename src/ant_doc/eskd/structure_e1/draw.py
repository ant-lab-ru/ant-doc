from __future__ import annotations

import heapq
import math
from dataclasses import dataclass, field

from ...font import TEXT_SIZE, Font
from ...geometry import THICK, Sheet
from ...sheet import (
    FORMATS,
    GRAPH_26_GAP,
    GRAPH_26_RIGHT,
    STAMP_H,
    STAMP_W,
    Stamp,
    draw_frame,
    formats_up_to,
)
from .clearance import crowded_links

FORWARD, BOTH, NONE = "forward", "both", "none"

MIN_CELL_WIDTH, MIN_CELL_HEIGHT = 40, 18
MIN_LANE_WIDTH = 16
UNUSED_LANE_WIDTH = 10
PATH_STEP_X, PATH_STEP_Y = MIN_CELL_WIDTH + MIN_LANE_WIDTH, MIN_CELL_HEIGHT + MIN_LANE_WIDTH
TEXT_LINE_HEIGHT = 7
BLOCK_PADDING = 1
MAX_BLOCK_TEXT_LINES = 4
PARALLEL_LINE_STEP = 3
ARROW_CLEARANCE = 4
TURN_PENALTY = 4
FRAME_MARGIN = 10
PICTURE_MARGIN = 3
STAMP_CLEARANCE = 10
TOP_UNDER_GRAPH_26 = 21
LINE_TO_LABEL_GAP = 1
LABEL_TO_BLOCK_GAP = 3
LABEL_TARGET_WIDTH = 35
TOLERANCE = 0.01


class LayoutError(Exception):
    pass


LEFT, RIGHT, TOP, BOTTOM = "left", "right", "top", "bottom"
VERTICAL, HORIZONTAL = "v", "h"


@dataclass
class Placed:
    code: str
    lines: list
    row: int
    column: int
    rows: int
    columns: int
    x: float = 0
    y: float = 0
    w: float = 0
    h: float = 0

    def lane(self, side: str) -> int:
        return {LEFT: self.column, RIGHT: self.column + self.columns,
                TOP: self.row, BOTTOM: self.row + self.rows}[side]


@dataclass
class Label:
    lines: list = field(default_factory=list)
    span: float = 0
    turned: bool = False
    x: float = 0
    y: float = 0

    @property
    def w(self) -> float:
        return len(self.lines) * TEXT_LINE_HEIGHT if self.turned else self.span

    @property
    def h(self) -> float:
        return self.span if self.turned else len(self.lines) * TEXT_LINE_HEIGHT


@dataclass
class Route:
    points: list
    label: Label = field(default_factory=Label)
    at_end: bool = True
    at_start: bool = False


@dataclass
class Layout:
    blocks: list
    routes: list
    width: float = 0
    height: float = 0
    field: list = field(default_factory=list)


@dataclass
class Mesh:
    cells_w: list
    cells_h: list
    lanes_w: list
    lanes_h: list
    xs: list = field(default_factory=list)
    ys: list = field(default_factory=list)

    def __post_init__(self):
        self.xs, self.ys = _starts(self.cells_w, self.lanes_w), _starts(self.cells_h, self.lanes_h)

    def cells(self, axis: str) -> list:
        return self.cells_w if axis == VERTICAL else self.cells_h

    def lanes(self, axis: str) -> list:
        return self.lanes_w if axis == VERTICAL else self.lanes_h

    def starts(self, axis: str) -> list:
        return self.xs if axis == VERTICAL else self.ys

    def lane(self, axis: str, index: int) -> tuple:
        starts, cells = self.starts(axis), self.cells(axis)
        width = self.lanes(axis)[index]
        if index < len(starts):
            return (starts[index] - width, width)
        return (starts[-1] + cells[-1], width)

    def middle(self, axis: str, index: int) -> float:
        start, width = self.lane(axis, index)
        return start + width / 2

    def at(self, axis: str, value: float):
        for index in range(len(self.lanes(axis))):
            start, width = self.lane(axis, index)
            if start - TOLERANCE <= value <= start + width + TOLERANCE:
                return index
        return None


def _starts(cells: list, lanes: list) -> list:
    starts, value = [], 0.0
    for index, size in enumerate(cells):
        value += lanes[index]
        starts.append(value)
        value += size
    return starts


def build(stamp: Stamp, font: Font, description, max_sheet: str):
    grid = description.grid
    placed = _blocks(font, description.blocks, grid)
    links = description.links
    ways = _find_paths(placed, grid, links)
    labels = {id(link): _wrap_label(font, link.label) for link in links}
    mesh = _smallest_mesh(grid)
    _position_blocks(mesh, placed)
    carriers, busy = _label_carriers(mesh, placed, links, ways, labels, tracks={})
    mesh = _expand_mesh_for_labels(font, mesh, placed, links, ways, labels, carriers, busy)
    _position_blocks(mesh, placed)
    routes = _routes(mesh, placed, links, ways, labels, carriers)
    crowded = crowded_links(links, routes)
    if crowded:
        raise LayoutError("линии связей сливаются или идут ближе 3 мм: " + "; ".join(crowded)
                          + " — переставьте блоки в сетке")
    layout = _measure(Layout(list(placed.values()), routes))
    picture = _picture(font, layout)
    for fmt in formats_up_to(max_sheet):
        width, height = FORMATS[fmt]
        if _move_into_sheet_field(layout, width, height):
            sheet = Sheet(width, height)
            _draw(sheet, font, layout)
            draw_frame(sheet, font, fmt, stamp, "1", sheets=1)
            return sheet, fmt, picture
    raise LayoutError(f"сетка {len(grid[0])} × {len(grid)} клеток не помещается на {max_sheet}: "
                     "уберите клетки, укрупните схему или сократите надписи связей")


def _picture(font: Font, layout: Layout) -> Sheet:
    _shift(layout, PICTURE_MARGIN - layout.field[0], PICTURE_MARGIN - layout.field[1])
    picture = Sheet(layout.width + 2 * PICTURE_MARGIN, layout.height + 2 * PICTURE_MARGIN)
    _draw(picture, font, layout)
    return picture


def _blocks(font: Font, blocks: list, grid: list) -> dict:
    cells = {}
    for row, line in enumerate(grid):
        for column, code in enumerate(line):
            if code is not None:
                cells.setdefault(code, []).append((row, column))
    placed, problems = {}, []
    for block in blocks:
        rows = [row for row, _ in cells[block.code]]
        columns = [column for _, column in cells[block.code]]
        item = Placed(block.code, block.lines, min(rows), min(columns),
                      max(rows) - min(rows) + 1, max(columns) - min(columns) + 1)
        item.w = item.columns * MIN_CELL_WIDTH + (item.columns - 1) * MIN_LANE_WIDTH
        item.h = item.rows * MIN_CELL_HEIGHT + (item.rows - 1) * MIN_LANE_WIDTH
        placed[block.code] = item
        problems += _text_problems(font, item)
    if problems:
        raise LayoutError("; ".join(problems))
    return placed


def _text_problems(font: Font, block: Placed) -> list:
    width = block.w - 2 * BLOCK_PADDING
    long = [word for text in block.lines for word in text.split(" ") if font.width(word, TEXT_SIZE) > width]
    if long:
        return [f"блок «{block.code}»: слово «{long[0]}» шире клетки — растяните блок в сетке"]
    lines = _text_lines(font, block)
    if len(lines) > MAX_BLOCK_TEXT_LINES:
        return [f"блок «{block.code}»: строк текста {len(lines)}, больше {MAX_BLOCK_TEXT_LINES} не ставим — "
                "растяните блок в сетке или сократите наименование"]
    return []


def _text_lines(font: Font, block: Placed) -> list:
    return [line for text in block.lines for line in font.wrap(text, block.w - 2 * BLOCK_PADDING, TEXT_SIZE)]


def _position_blocks(mesh: Mesh, placed: dict):
    for block in placed.values():
        last_column, last_row = block.column + block.columns - 1, block.row + block.rows - 1
        block.x, block.y = mesh.xs[block.column], mesh.ys[block.row]
        block.w = mesh.xs[last_column] + mesh.cells_w[last_column] - block.x
        block.h = mesh.ys[last_row] + mesh.cells_h[last_row] - block.y


def _wrap_label(font: Font, text: str) -> Label:
    words = text.split()
    if not words:
        return Label()
    count = min(max(1, math.ceil(font.width(text, TEXT_SIZE) / LABEL_TARGET_WIDTH)), len(words))
    lines = _balance_line_lengths(font, words, count)
    return Label(lines, max(font.width(line, TEXT_SIZE) for line in lines))


def _balance_line_lengths(font: Font, words: list, count: int) -> list:
    total = len(words)
    best = [[None] * (count + 1) for _ in range(total + 1)]
    cut = [[0] * (count + 1) for _ in range(total + 1)]
    best[0][0] = 0.0
    for taken in range(1, total + 1):
        for number in range(1, count + 1):
            for before in range(taken):
                if best[before][number - 1] is None:
                    continue
                width = font.width(" ".join(words[before:taken]), TEXT_SIZE)
                value = max(best[before][number - 1], width)
                if best[taken][number] is None or value < best[taken][number]:
                    best[taken][number] = value
                    cut[taken][number] = before
    lines, taken = [], total
    for number in range(count, 0, -1):
        before = cut[taken][number]
        lines.append(" ".join(words[before:taken]))
        taken = before
    return list(reversed(lines))


def _find_paths(placed: dict, grid: list, links: list) -> dict:
    walls = _lane_segments_inside_blocks(grid)
    ways = {}
    for link in links:
        first, second = placed[link.source], placed[link.target]
        out_side, into_side = _facing_sides(first, second)
        ways[id(link)] = (out_side, into_side,
                          _shortest_path(first, out_side, second, into_side, walls, grid))
    return ways


def _facing_sides(first: Placed, second: Placed) -> tuple:
    columns = _overlap_range(first.column, first.columns, second.column, second.columns)
    rows = _overlap_range(first.row, first.rows, second.row, second.rows)
    dx = ((second.column + second.columns / 2) - (first.column + first.columns / 2)) * PATH_STEP_X
    dy = ((second.row + second.rows / 2) - (first.row + first.rows / 2)) * PATH_STEP_Y
    if columns and not rows:
        return (BOTTOM, TOP) if second.row > first.row else (TOP, BOTTOM)
    if rows and not columns:
        return (RIGHT, LEFT) if second.column > first.column else (LEFT, RIGHT)
    across = abs((second.column + second.columns / 2) - (first.column + first.columns / 2))
    down = abs((second.row + second.rows / 2) - (first.row + first.rows / 2))
    mostly_horizontal, mostly_vertical = across >= 2 * down, down >= 2 * across
    if abs(dx) >= abs(dy):
        if mostly_horizontal:
            return (RIGHT if dx >= 0 else LEFT, TOP if dy > 0 else BOTTOM)
        return (RIGHT, LEFT) if dx >= 0 else (LEFT, RIGHT)
    if mostly_vertical:
        return (BOTTOM if dy >= 0 else TOP, LEFT if dx > 0 else RIGHT)
    return (BOTTOM, TOP) if dy >= 0 else (TOP, BOTTOM)


def _overlap_range(first: int, first_count: int, second: int, second_count: int) -> bool:
    return first < second + second_count and second < first + first_count


def _lane_segments_inside_blocks(grid: list) -> set:
    walls = set()
    for row, line in enumerate(grid):
        for column, code in enumerate(line):
            if code is None:
                continue
            if column + 1 < len(line) and line[column + 1] == code:
                walls.add((VERTICAL, column + 1, row))
            if row + 1 < len(grid) and grid[row + 1][column] == code:
                walls.add((HORIZONTAL, row + 1, column))
    return walls


def _shortest_path(first: Placed, out_side: str, second: Placed, into_side: str, walls: set, grid: list) -> list:
    columns, rows = len(grid[0]), len(grid)
    starts, finishes = _ends(first, out_side), set(_ends(second, into_side))
    order = 0
    queue = [(0.0, order, node, "", None) for node in starts]
    heapq.heapify(queue)
    came = {}
    while queue:
        cost, _, node, axis, previous = heapq.heappop(queue)
        if (node, axis) in came:
            continue
        came[(node, axis)] = previous
        if node in finishes:
            way, state = [node], (node, axis)
            while came[state] is not None:
                state = came[state]
                way.append(state[0])
            return list(reversed(way))
        for other, length, moved in _steps(node, columns, rows, walls):
            if (other, moved) in came:
                continue
            order += 1
            heapq.heappush(queue, (cost + length + (0 if axis in ("", moved) else TURN_PENALTY), order,
                                   other, moved, (node, axis)))
    return [starts[0], sorted(finishes)[0]]


def _ends(block: Placed, side: str) -> list:
    lane = block.lane(side)
    if side in (LEFT, RIGHT):
        return [(lane, row) for row in range(block.row, block.row + block.rows + 1)]
    return [(column, lane) for column in range(block.column, block.column + block.columns + 1)]


def _steps(node: tuple, columns: int, rows: int, walls: set):
    column, row = node
    if row > 0 and (VERTICAL, column, row - 1) not in walls:
        yield (column, row - 1), PATH_STEP_Y, VERTICAL
    if row < rows and (VERTICAL, column, row) not in walls:
        yield (column, row + 1), PATH_STEP_Y, VERTICAL
    if column > 0 and (HORIZONTAL, row, column - 1) not in walls:
        yield (column - 1, row), PATH_STEP_X, HORIZONTAL
    if column < columns and (HORIZONTAL, row, column) not in walls:
        yield (column + 1, row), PATH_STEP_X, HORIZONTAL


def _smallest_mesh(grid: list) -> Mesh:
    columns, rows = len(grid[0]), len(grid)
    return Mesh([MIN_CELL_WIDTH] * columns, [MIN_CELL_HEIGHT] * rows,
                [MIN_LANE_WIDTH] * (columns + 1), [MIN_LANE_WIDTH] * (rows + 1))


def _label_carriers(mesh: Mesh, placed: dict, links: list, ways: dict, labels: dict, tracks: dict) -> tuple:
    spots = _spots(mesh, placed, links, ways, labels)
    carriers, busy = {}, set()
    for link in links:
        points = _line(mesh, placed, link, ways, spots, tracks)
        carriers[id(link)] = _longest_segment(mesh, points)
        busy |= _lanes_touched_by(mesh, points)
    return carriers, busy


def _lanes_touched_by(mesh: Mesh, points: list) -> set:
    lanes = set()
    for first, second in zip(points, points[1:]):
        for axis, low, high in ((VERTICAL, min(first[0], second[0]), max(first[0], second[0])),
                                (HORIZONTAL, min(first[1], second[1]), max(first[1], second[1]))):
            for index in range(len(mesh.lanes(axis))):
                start, width = mesh.lane(axis, index)
                if start - TOLERANCE <= high and low <= start + width + TOLERANCE:
                    lanes.add((axis, index))
    return lanes


def _longest_segment(mesh: Mesh, points: list) -> tuple:
    lengths = [abs(points[index][0] - points[index + 1][0]) + abs(points[index][1] - points[index + 1][1])
               for index in range(len(points) - 1)]
    if not lengths:
        return (0, VERTICAL, 0, False)
    index = max(range(len(lengths)), key=lambda number: lengths[number])
    (x1, y1), (x2, y2) = points[index], points[index + 1]
    if abs(x2 - x1) >= abs(y2 - y1):
        lane = _lane_containing(mesh, VERTICAL, min(x1, x2), max(x1, x2))
        if lane is not None:
            return (index, VERTICAL, lane, False)
        return (index, HORIZONTAL, mesh.at(HORIZONTAL, (y1 + y2) / 2) or 0, True)
    lane = _lane_containing(mesh, HORIZONTAL, min(y1, y2), max(y1, y2))
    if lane is not None:
        return (index, HORIZONTAL, lane, False)
    return (index, VERTICAL, mesh.at(VERTICAL, (x1 + x2) / 2) or 0, True)


def _lane_containing(mesh: Mesh, axis: str, low: float, high: float):
    for index in range(len(mesh.lanes(axis))):
        start, width = mesh.lane(axis, index)
        if start - TOLERANCE <= low and high <= start + width + TOLERANCE:
            return index
    return None


def _expand_mesh_for_labels(font: Font, mesh: Mesh, placed: dict, links: list, ways: dict, labels: dict,
         carriers: dict, busy: set) -> Mesh:
    lanes = {VERTICAL: list(mesh.lanes_w), HORIZONTAL: list(mesh.lanes_h)}
    for axis in (VERTICAL, HORIZONTAL):
        for index in range(len(lanes[axis])):
            if (axis, index) not in busy:
                lanes[axis][index] = UNUSED_LANE_WIDTH
    along = {}
    for link in links:
        label = labels[id(link)]
        _, axis, index, is_along = carriers[id(link)]
        if is_along:
            along.setdefault((axis, index), []).append(link)
        elif label.lines:
            lanes[axis][index] = max(lanes[axis][index], label.span + 2 * LABEL_TO_BLOCK_GAP)
    for (axis, index), items in along.items():
        need = sum(_thickness(labels[id(link)]) for link in items) + 2 * ARROW_CLEARANCE
        lanes[axis][index] = max(lanes[axis][index], need)

    cells = {VERTICAL: list(mesh.cells_w), HORIZONTAL: list(mesh.cells_h)}
    stretched = Mesh(cells[VERTICAL], cells[HORIZONTAL], lanes[VERTICAL], lanes[HORIZONTAL])
    _position_blocks(stretched, placed)
    for block in placed.values():
        need = len(_text_lines(font, block)) * TEXT_LINE_HEIGHT + 2 * BLOCK_PADDING
        _stretch_cells(cells[HORIZONTAL], lanes[HORIZONTAL],
              list(range(block.row, block.row + block.rows)), need)

    for items in _group_links_by_block_pair(links, ways).values():
        if len(items) < 2:
            continue
        first, second = placed[items[0].source], placed[items[0].target]
        need = sum(_gaps(labels, items)) + 2 * ARROW_CLEARANCE
        if ways[id(items[0])][0] in (LEFT, RIGHT):
            common = _shared_cells(first.row, first.rows, second.row, second.rows)
            _stretch_cells(cells[HORIZONTAL], lanes[HORIZONTAL], common, need)
        else:
            common = _shared_cells(first.column, first.columns, second.column, second.columns)
            _stretch_cells(cells[VERTICAL], lanes[VERTICAL], common, need)
    return Mesh(cells[VERTICAL], cells[HORIZONTAL], lanes[VERTICAL], lanes[HORIZONTAL])


def _thickness(label: Label) -> float:
    return max(PARALLEL_LINE_STEP, len(label.lines) * TEXT_LINE_HEIGHT + 2 * LINE_TO_LABEL_GAP)


def _gaps(labels: dict, items: list) -> list:
    return [_thickness(labels[id(link)]) for link in items[1:]]


def _group_links_by_block_pair(links: list, ways: dict) -> dict:
    result = {}
    for link in links:
        result.setdefault(frozenset((link.source, link.target)), []).append(link)
    return result


def _shared_cells(first: int, first_count: int, second: int, second_count: int) -> list:
    return list(range(max(first, second), min(first + first_count, second + second_count)))


def _stretch_cells(cells: list, lanes: list, common: list, need: float):
    if not common:
        return
    have = sum(cells[index] for index in common) + sum(lanes[index] for index in common[1:])
    if have < need:
        for index in common:
            cells[index] += (need - have) / len(common)


def _routes(mesh: Mesh, placed: dict, links: list, ways: dict, labels: dict, carriers: dict) -> list:
    spots = _spots(mesh, placed, links, ways, labels)
    tracks = _tracks(links, labels, carriers)
    drawn = [(link, _line(mesh, placed, link, ways, spots, tracks)) for link in links]
    busy = [(block.x, block.y, block.x + block.w, block.y + block.h) for block in placed.values()]
    for _, points in drawn:
        busy += _strips(points)
    routes = []
    for link, points in drawn:
        label = labels[id(link)]
        if label.lines:
            _put(label, points, _longest_segment(mesh, points), busy)
            busy.append((label.x, label.y, label.x + label.w, label.y + label.h))
        routes.append(Route(points, label, *_arrows(link)))
    return routes


def _strips(points: list) -> list:
    strips = []
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        strips.append((min(x1, x2) - LINE_TO_LABEL_GAP, min(y1, y2) - LINE_TO_LABEL_GAP,
                       max(x1, x2) + LINE_TO_LABEL_GAP, max(y1, y2) + LINE_TO_LABEL_GAP))
    return strips


def _line(mesh: Mesh, placed: dict, link, ways: dict, spots: dict, tracks: dict) -> list:
    out_side, into_side, way = ways[id(link)]
    first, second = placed[link.source], placed[link.target]
    start = _port_point(first, out_side, spots[(link.source, out_side, id(link))])
    finish = _port_point(second, into_side, spots[(link.target, into_side, id(link))])
    if _clear(placed, start, finish):
        return [start, finish]
    return _straighten(_points(mesh, start, finish, out_side, into_side,
                               first.lane(out_side), second.lane(into_side),
                               way, tracks, link))


def _clear(placed: dict, start: tuple, finish: tuple) -> bool:
    if abs(start[0] - finish[0]) > TOLERANCE and abs(start[1] - finish[1]) > TOLERANCE:
        return False
    low_x, high_x = sorted((start[0], finish[0]))
    low_y, high_y = sorted((start[1], finish[1]))
    for block in placed.values():
        if (block.x + TOLERANCE < high_x and low_x < block.x + block.w - TOLERANCE
                and block.y + TOLERANCE < high_y and low_y < block.y + block.h - TOLERANCE):
            return False
    return True


def _spots(mesh: Mesh, placed: dict, links: list, ways: dict, labels: dict) -> dict:
    sides = {}
    for link in links:
        out_side, into_side, _ = ways[id(link)]
        sides.setdefault((link.source, out_side), []).append(link)
        sides.setdefault((link.target, into_side), []).append(link)
    spots = {}
    for (code, side), items in sides.items():
        block = placed[code]
        along = block.h if side in (LEFT, RIGHT) else block.w
        start = block.y if side in (LEFT, RIGHT) else block.x
        for index, link in enumerate(items):
            spots[(code, side, id(link))] = start + along * (index + 1) / (len(items) + 1)
    for items in _group_links_by_block_pair(links, ways).values():
        out_side, into_side, _ = ways[id(items[0])]
        first, second = placed[items[0].source], placed[items[0].target]
        shared = _shared(first, second, out_side)
        if shared is None:
            continue
        low, high = shared
        gaps = _gaps(labels, items)
        spot = (low + high) / 2 - sum(gaps) / 2
        for index, link in enumerate(items):
            if index:
                spot += gaps[index - 1]
            out, into, _ = ways[id(link)]
            spots[(link.source, out, id(link))] = spots[(link.target, into, id(link))] = spot
    return spots


def _shared(first: Placed, second: Placed, out_side: str):
    if out_side in (LEFT, RIGHT):
        low, high = max(first.y, second.y), min(first.y + first.h, second.y + second.h)
    else:
        low, high = max(first.x, second.x), min(first.x + first.w, second.x + second.w)
    return (low, high) if high - low >= PARALLEL_LINE_STEP else None


def _tracks(links: list, labels: dict, carriers: dict) -> dict:
    lanes = {}
    for link in links:
        _, axis, index, is_along = carriers[id(link)]
        if is_along:
            lanes.setdefault((axis, index), []).append(link)
    tracks = {}
    for lane, items in lanes.items():
        widths = [_thickness(labels[id(link)]) for link in items]
        shift = -sum(widths) / 2
        for link, width in zip(items, widths):
            tracks[(lane, id(link))] = shift + width / 2
            shift += width
    return tracks


def _track(mesh: Mesh, lane: tuple, link, tracks: dict) -> float:
    shift = tracks.get((lane, id(link)), 0.0)
    limit = mesh.lane(lane[0], lane[1])[1] / 2 - ARROW_CLEARANCE
    return max(-limit, min(limit, shift))


def _corridors(way: list, out_side: str) -> list:
    if len(way) < 2:
        column, row = way[0]
        return [(VERTICAL, column)] if out_side in (LEFT, RIGHT) else [(HORIZONTAL, row)]
    result = []
    for (first_column, first_row), (second_column, _) in zip(way, way[1:]):
        lane = (VERTICAL, first_column) if first_column == second_column else (HORIZONTAL, first_row)
        if not result or result[-1] != lane:
            result.append(lane)
    return result


def _points(mesh: Mesh, start: tuple, finish: tuple, out_side: str, into_side: str, out_lane: int,
            into_lane: int, way: list, tracks: dict, link) -> list:
    points, current = [start], start
    for lane in _leaving(_corridors(way, out_side), out_side, into_side, out_lane, into_lane):
        axis, index = lane
        if axis == VERTICAL:
            current = (mesh.middle(axis, index) + _track(mesh, lane, link, tracks), current[1])
        else:
            current = (current[0], mesh.middle(axis, index) + _track(mesh, lane, link, tracks))
        points.append(current)
    points += [(current[0], finish[1]) if axis == VERTICAL else (finish[0], current[1]), finish]
    return points


def _leaving(corridors: list, out_side: str, into_side: str, out_lane: int, into_lane: int) -> list:
    out_axis = VERTICAL if out_side in (LEFT, RIGHT) else HORIZONTAL
    into_axis = VERTICAL if into_side in (LEFT, RIGHT) else HORIZONTAL
    lanes = list(corridors)
    if lanes[0][0] != out_axis:
        lanes.insert(0, (out_axis, out_lane))
    if lanes[-1][0] != into_axis:
        lanes.append((into_axis, into_lane))
    return lanes


def _port_point(block: Placed, side: str, port: float) -> tuple:
    if side == LEFT:
        return (block.x, port)
    if side == RIGHT:
        return (block.x + block.w, port)
    if side == TOP:
        return (port, block.y)
    return (port, block.y + block.h)


def _arrows(link) -> tuple:
    return (link.arrows != NONE, link.arrows == BOTH)


def _straighten(points: list) -> list:
    result = []
    for point in points:
        if not result or abs(point[0] - result[-1][0]) > TOLERANCE or abs(point[1] - result[-1][1]) > TOLERANCE:
            result.append(point)
    trimmed = result[:1]
    for point, following in zip(result[1:], result[2:]):
        before = trimmed[-1]
        straight = ((abs(before[0] - point[0]) < TOLERANCE and abs(point[0] - following[0]) < TOLERANCE)
                    or (abs(before[1] - point[1]) < TOLERANCE and abs(point[1] - following[1]) < TOLERANCE))
        if not straight:
            trimmed.append(point)
    return trimmed + result[-1:] if len(result) > 1 else result


def _put(label: Label, points: list, carrier: tuple, busy: list):
    index = min(carrier[0], len(points) - 2)
    (x1, y1), (x2, y2) = points[index], points[index + 1]
    label.turned = abs(x2 - x1) < abs(y2 - y1)
    if label.turned:
        middle = (y1 + y2) / 2 - label.span / 2
        places = [(min(x1, x2) - LINE_TO_LABEL_GAP - label.w, middle), (max(x1, x2) + LINE_TO_LABEL_GAP, middle)]
    else:
        middle = (x1 + x2) / 2 - label.span / 2
        places = [(middle, min(y1, y2) - LINE_TO_LABEL_GAP - label.h), (middle, max(y1, y2) + LINE_TO_LABEL_GAP)]
    for x, y in places:
        if not any(_overlap((x, y, x + label.w, y + label.h), taken) for taken in busy):
            label.x, label.y = x, y
            return
    label.x, label.y = places[0]


def _overlap(first: tuple, second: tuple) -> bool:
    return (first[0] < second[2] - TOLERANCE and second[0] < first[2] - TOLERANCE
            and first[1] < second[3] - TOLERANCE and second[1] < first[3] - TOLERANCE)


def _measure(layout: Layout) -> Layout:
    xs = [block.x for block in layout.blocks] + [block.x + block.w for block in layout.blocks]
    ys = [block.y for block in layout.blocks] + [block.y + block.h for block in layout.blocks]
    for route in layout.routes:
        xs += [x for x, _ in route.points]
        ys += [y for _, y in route.points]
        if route.label.lines:
            xs += [route.label.x, route.label.x + route.label.w]
            ys += [route.label.y, route.label.y + route.label.h]
    layout.field = [min(xs), min(ys), max(xs), max(ys)]
    layout.width = layout.field[2] - layout.field[0]
    layout.height = layout.field[3] - layout.field[1]
    return layout


def _move_into_sheet_field(layout: Layout, width: float, height: float) -> bool:
    left, top = 20 + FRAME_MARGIN, 5 + FRAME_MARGIN
    areas = ((width - 5 - FRAME_MARGIN, height - 5 - STAMP_H["1"] - STAMP_CLEARANCE),
             (width - 5 - STAMP_W - STAMP_CLEARANCE, height - 5 - FRAME_MARGIN))
    for right, bottom in areas:
        if layout.width > right - left or layout.height > bottom - top:
            continue
        x = left + (right - left - layout.width) / 2
        y = top + (bottom - top - layout.height) / 2
        if x < GRAPH_26_RIGHT + GRAPH_26_GAP and y < TOP_UNDER_GRAPH_26:
            if GRAPH_26_RIGHT + GRAPH_26_GAP + layout.width <= right:
                x = GRAPH_26_RIGHT + GRAPH_26_GAP
            else:
                y = TOP_UNDER_GRAPH_26
                if y + layout.height > bottom:
                    continue
        _shift(layout, x - layout.field[0], y - layout.field[1])
        return True
    return False


def _shift(layout: Layout, dx: float, dy: float):
    for block in layout.blocks:
        block.x += dx
        block.y += dy
    for route in layout.routes:
        route.points = [(x + dx, y + dy) for x, y in route.points]
        route.label.x += dx
        route.label.y += dy
    layout.field = [layout.field[0] + dx, layout.field[1] + dy,
                    layout.field[2] + dx, layout.field[3] + dy]


def _draw(sheet: Sheet, font: Font, layout: Layout):
    for route in layout.routes:
        _route(sheet, route)
    for block in layout.blocks:
        _block(sheet, font, block)
    for route in layout.routes:
        _text(sheet, route.label)


def _block(sheet: Sheet, font: Font, block: Placed):
    sheet.rect(block.x, block.y, block.w, block.h, THICK)
    lines = _text_lines(font, block)
    top = block.y + (block.h - TEXT_LINE_HEIGHT * len(lines)) / 2
    for index, line in enumerate(lines):
        sheet.text(block.x, top + index * TEXT_LINE_HEIGHT, block.w, TEXT_LINE_HEIGHT, line, size=TEXT_SIZE)


def _route(sheet: Sheet, route: Route):
    segments = list(zip(route.points, route.points[1:]))
    for index, ((x1, y1), (x2, y2)) in enumerate(segments):
        is_first, is_last = index == 0, index == len(segments) - 1
        sheet.line(x1, y1, x2, y2, arrow_at_end=is_last and route.at_end, arrow_at_start=is_first and route.at_start)


def _text(sheet: Sheet, label: Label):
    for index, line in enumerate(label.lines):
        if label.turned:
            sheet.text(label.x + index * TEXT_LINE_HEIGHT, label.y, TEXT_LINE_HEIGHT, label.span, line,
                       size=TEXT_SIZE, rotate=90)
        else:
            sheet.text(label.x, label.y + index * TEXT_LINE_HEIGHT, label.span, TEXT_LINE_HEIGHT, line, size=TEXT_SIZE)
