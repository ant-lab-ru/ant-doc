import pytest
from measuring import INSTRUMENT_ERROR

TABLE_1 = {"А4": (210, 297), "А3": (297, 420), "А2": (420, 594), "А1": (594, 841)}


def test_sheet_sides(sheet, sheet_format):
    assert sorted((sheet.width, sheet.height)) == pytest.approx(TABLE_1[sheet_format], abs=INSTRUMENT_ERROR)
