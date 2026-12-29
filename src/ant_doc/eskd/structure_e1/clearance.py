from __future__ import annotations

from itertools import combinations

MIN_DISTANCE_BETWEEN_PARALLEL_LINES = 3
ROUNDING = 0.01


def crowded_links(links: list, routes: list) -> list[str]:
    return [f"{_name(first)} и {_name(second)}"
            for (first, first_route), (second, second_route) in combinations(zip(links, routes), 2)
            if _too_close(first_route.points, second_route.points)]


def _name(link) -> str:
    return f"«{link.source} — {link.target}{', ' + link.label if link.label else ''}»"


def _too_close(first: list, second: list) -> bool:
    return any(_parallel_and_close(a, b)
               for a in zip(first, first[1:]) for b in zip(second, second[1:]))


def _parallel_and_close(first: tuple, second: tuple) -> bool:
    for along, across in ((0, 1), (1, 0)):
        if _is_straight(first, across) and _is_straight(second, across):
            overlap = min(_end(first, along), _end(second, along)) - max(_start(first, along), _start(second, along))
            distance = abs(first[0][across] - second[0][across])
            if overlap > ROUNDING and distance < MIN_DISTANCE_BETWEEN_PARALLEL_LINES - ROUNDING:
                return True
    return False


def _is_straight(segment: tuple, across: int) -> bool:
    return abs(segment[0][across] - segment[1][across]) <= ROUNDING


def _start(segment: tuple, along: int) -> float:
    return min(segment[0][along], segment[1][along])


def _end(segment: tuple, along: int) -> float:
    return max(segment[0][along], segment[1][along])
