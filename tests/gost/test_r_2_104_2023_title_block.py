import pytest
from ant_doc.font import Font
from ant_doc.geometry import Sheet
from ant_doc.render import write
from ant_doc.sheet import Stamp, draw_frame
from measuring import Box, MeasuredSheet

MAIN_LINE = 0.5
TITLE_BLOCK_WIDTH = 185
CHANGES = [(0, 7), (7, 17), (17, 40), (40, 55), (55, 65)]
SIGNATURES = [(0, 17), (17, 40), (40, 55), (55, 65)]


def rows(columns, top, count):
    return [Box(x0, top + 5 * row, x1, top + 5 * row + 5) for row in range(count) for x0, x1 in columns]


FORM_1 = {
    "графа 1": [Box(65, 15, 135, 40)],
    "графа 2": [Box(65, 0, 185, 15)],
    "графа 3": [Box(65, 40, 135, 55)],
    "графа 4": [Box(135, 20, 140, 35), Box(140, 20, 145, 35), Box(145, 20, 150, 35)],
    "графа 5": [Box(150, 20, 167, 35)],
    "графа 6": [Box(167, 20, 185, 35)],
    "графа 7": [Box(135, 35, 155, 40)],
    "графа 8": [Box(155, 35, 185, 40)],
    "графа 9": [Box(135, 40, 185, 55)],
    "графы 10–13": rows(SIGNATURES, 25, 6),
    "графы 14–18": rows(CHANGES, 0, 5),
}
FORM_2 = {
    "графа 1": [Box(65, 15, 135, 40)],
    "графа 2": [Box(65, 0, 185, 15)],
    "графа 4": [Box(135, 20, 140, 25), Box(140, 20, 145, 25), Box(145, 20, 150, 25)],
    "графа 7": [Box(150, 20, 165, 25)],
    "графа 8": [Box(165, 20, 185, 25)],
    "графа 9": [Box(135, 25, 185, 40)],
    "графы 10–13": rows(SIGNATURES, 15, 5),
    "графы 14–18": rows(CHANGES, 0, 3),
}
FORM_2A = {
    "графа 2": [Box(65, 0, 175, 15)],
    "графа 7": [Box(175, 5, 185, 15)],
    "графы 14–18": rows(CHANGES, 0, 3),
}
LABELS_OF_FORM_1 = {
    "Изм.": Box(0, 20, 7, 25), "№ докум.": Box(17, 20, 40, 25), "Дата": Box(55, 20, 65, 25),
    "Разраб.": Box(0, 25, 17, 30), "Пров.": Box(0, 30, 17, 35), "Т. контр.": Box(0, 35, 17, 40),
    "Н. контр.": Box(0, 45, 17, 50), "Утв.": Box(0, 50, 17, 55),
    "Лит.": Box(135, 15, 150, 20), "Масса": Box(150, 15, 167, 20), "Масштаб": Box(167, 15, 185, 20),
}
SIDE_STRIP_FROM_BOTTOM = {"графа 19": (0, 25), "графа 20": (25, 60), "графа 21": (60, 85), "графа 22": (85, 110),
                          "графа 23": (110, 145), "графа 24": (167, 227), "графа 25": (227, 287)}


def title_block(sheet, height=55) -> Box:
    return Box(sheet.width - 5 - TITLE_BLOCK_WIDTH, sheet.height - 5 - height, sheet.width - 5, sheet.height - 5)


def assert_graphs_are_drawn(sheet, corner: Box, graphs: list[Box]):
    for graph in graphs:
        placed = graph.moved(corner.x0, corner.y0)
        assert all(sheet.is_drawn(side) for side in placed.sides()), graph
        assert not sheet.is_crossed(placed), graph


def blank_sheet(folder, form: str) -> MeasuredSheet:
    blank = Sheet(210, 297)
    draw_frame(blank, Font(), "А4", Stamp("АБВГ.000000.001", "Прибор"), form, 1, 2)
    write([blank], Font(), folder / "1.pdf")
    return MeasuredSheet(folder / "1.pdf")


def test_a4_is_portrait(sheet, sheet_format):
    if sheet_format == "А4":
        assert sheet.width < sheet.height


def test_frame_margins(sheet):
    frame = Box(20, 5, sheet.width - 5, sheet.height - 5)
    assert all(sheet.is_drawn(side, MAIN_LINE) for side in frame.sides())


@pytest.mark.parametrize("graph", FORM_1)
def test_form_1_graph_sizes(sheet, graph):
    assert_graphs_are_drawn(sheet, title_block(sheet), FORM_1[graph])


@pytest.mark.parametrize("graph", FORM_2)
def test_form_2_graph_sizes(tmp_path, graph):
    sheet = blank_sheet(tmp_path, "2")
    assert_graphs_are_drawn(sheet, title_block(sheet, 40), FORM_2[graph])


@pytest.mark.parametrize("graph", FORM_2A)
def test_form_2a_graph_sizes(tmp_path, graph):
    sheet = blank_sheet(tmp_path, "2а")
    assert_graphs_are_drawn(sheet, title_block(sheet, 15), FORM_2A[graph])


def test_graphs_1_to_9_have_main_lines(sheet):
    corner = title_block(sheet)
    for number in range(1, 10):
        for graph in FORM_1[f"графа {number}"]:
            assert all(sheet.is_drawn(side, MAIN_LINE) for side in graph.moved(corner.x0, corner.y0).sides())


@pytest.mark.parametrize("graph", SIDE_STRIP_FROM_BOTTOM)
def test_side_graphs(sheet, graph):
    low, high = SIDE_STRIP_FROM_BOTTOM[graph]
    bottom = sheet.height - 5
    for x0, x1 in ((8, 13), (13, 20)):
        box = Box(x0, bottom - high, x1, bottom - low)
        assert all(sheet.is_drawn(side) for side in box.sides())
        assert not sheet.is_crossed(box)


def test_graph_26_size(sheet):
    box = Box(20, 5, 90, 19)
    assert all(sheet.is_drawn(side, MAIN_LINE) for side in box.sides())
    assert not sheet.is_crossed(box)


def test_graph_26_repeats_designation_upside_down(scheme):
    letters = scheme.rotated_text_in(Box(20, 5, 90, 19))
    assert sorted(letter for letter, _ in letters) == sorted("АБВГ.000000.001Э1")
    assert {angle for _, angle in letters} == {180}


@pytest.mark.parametrize("label", LABELS_OF_FORM_1)
def test_form_1_labels(scheme, label):
    corner = title_block(scheme)
    assert scheme.text_in(LABELS_OF_FORM_1[label].moved(corner.x0, corner.y0)) == label


def test_form_1_content(scheme):
    corner = title_block(scheme)
    content = {
        "графа 1": "Прибор Схема электрическая структурная",
        "графа 2": "АБВГ.000000.001 Э1",
        "графа 8": "Листов 1",
        "графа 9": "Завод",
    }
    for graph, text in content.items():
        assert scheme.text_in(FORM_1[graph][0].moved(corner.x0, corner.y0)) == text
    assert scheme.text_in(FORM_1["графа 4"][0].moved(corner.x0, corner.y0)) == "О"


def test_signers_stand_next_to_their_roles(scheme):
    corner = title_block(scheme)
    signers = {25: "И. И. Иванов", 30: "П. П. Петров", 35: "С. С. Сидоров", 45: "К. К. Кузнецов",
               50: "В. В. Васильев"}
    for top, name in signers.items():
        assert scheme.text_in(Box(17, top, 40, top + 5).moved(corner.x0, corner.y0)) == name


def test_graph_32_names_the_real_format(sheet, sheet_format):
    below_frame = Box(sheet.width - 190, sheet.height - 5, sheet.width, sheet.height)
    assert f"Формат {sheet_format}" in sheet.text_in(below_frame)
