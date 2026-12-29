from . import draw, read


def build(path, stamp, font, max_sheet):
    sheet, sheet_format = draw.build(stamp, font, read.load(path), max_sheet)
    return [sheet], sheet_format
