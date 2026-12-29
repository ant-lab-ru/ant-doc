import pytest
from schemes import GRID_FOR_SHEET, draw, scheme_for_sheet


@pytest.fixture(scope="session", params=GRID_FOR_SHEET)
def sheet_format(request):
    return request.param


@pytest.fixture(scope="session")
def sheet(sheet_format, tmp_path_factory):
    return draw(tmp_path_factory.mktemp(sheet_format), scheme_for_sheet(sheet_format))


@pytest.fixture(scope="session")
def scheme(tmp_path_factory):
    return draw(tmp_path_factory.mktemp("scheme"))
