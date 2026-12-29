from measuring import INSTRUMENT_ERROR

MAIN_LINE_LIMITS = (0.5, 1.4)


def test_only_main_and_thin_lines(scheme):
    widths = {round(segment.width, 2) for segment in scheme.segments}
    main = max(widths)
    assert MAIN_LINE_LIMITS[0] <= main <= MAIN_LINE_LIMITS[1]
    for thin in widths - {main}:
        assert main / 3 - INSTRUMENT_ERROR <= thin <= main / 2 + INSTRUMENT_ERROR


def test_same_kind_same_width(scheme):
    assert len({round(segment.width, 2) for segment in scheme.segments}) == 2
