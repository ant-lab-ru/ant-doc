from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__, project, render
from .documents import DOCUMENTS, recognize
from .eskd.structure_e1.draw import LayoutError
from .font import Font
from .geometry import Text
from .yaml_file import DescriptionError


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="ant-doc", description="Собирает документы по ГОСТ из описаний на YAML.",
        epilog="Описание называется <код изделия>-<код документа>.yml, например Спутник-Э1.yml. "
               f"Известные коды документов: {', '.join(DOCUMENTS)}.")
    parser.add_argument("paths", nargs="+", type=Path, metavar="путь", help="файл описания или папка с ними")
    parser.add_argument("--out", type=Path, metavar="папка", help="куда писать PDF (по умолчанию рядом с описанием)")
    parser.add_argument("--svg", action="store_true", help="записать рядом с описанием ещё и SVG для README: схему без рамки")
    parser.add_argument("--version", action="version", version=f"ant-doc {__version__}")
    args = parser.parse_args(argv)

    files, failed = [], False
    for path in args.paths:
        if path.is_dir():
            found = sorted(item for item in path.rglob("*.y*ml") if recognize(item) and project.is_in_docs(item))
            if not found:
                failed = _error(path, [f"нет описаний документов в папках {project.DOCS_FOLDER}"])
            files += found
        elif not path.is_file():
            failed = _error(path, ["файл не найден"])
        elif not recognize(path):
            failed = _error(path, ["имя должно быть <код изделия>-<код документа>.yml, "
                                   f"код документа — {', '.join(DOCUMENTS)}"])
        elif not project.is_in_docs(path):
            failed = _error(path, [f"описание должно лежать в папке {project.DOCS_FOLDER}"])
        else:
            files.append(path)

    font = Font()
    for path in files:
        failed = not _build(path, font, args.out, args.svg) or failed
    return 1 if failed else 0


def _build(path: Path, font: Font, out, svg: bool) -> bool:
    code, document = recognize(path)
    try:
        settings = project.find(path.resolve().parent)
    except DescriptionError as error:
        _error(path, error.errors)
        return False
    stamp = settings.stamp(code, document.code, document.name)
    try:
        sheets, sheet_format, picture = document.build(path, stamp, font, settings.max_sheet)
    except (DescriptionError, LayoutError) as error:
        _error(path, getattr(error, "errors", None) or [str(error)])
        return False

    folder = out or path.parent
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{settings.file_stem(code, document.code)}.pdf"
    render.write(sheets, font, target)
    print(f"{target} — {document.name}, {sheet_format}")
    if svg:
        target = path.with_suffix(".svg")
        render.write([picture], font, target)
        print(f"{target} — без рамки")
    text = "".join(item.text for sheet in sheets for item in sheet.items if isinstance(item, Text))
    if font.missing(text):
        print(f"  внимание: в шрифте нет знаков: {font.missing(text)}")
    for overflow in font.take_overflows():
        print(f"  внимание: текст не помещается в графу: «{overflow}»")
    if code not in settings.items or not settings.items[code].designation:
        print(f"  черновик: в {project.DOCS_FOLDER}/{project.FILE_NAME} нет обозначения изделия «{code}»")
    return True


def _error(path: Path, errors: list) -> bool:
    print(f"{path}: не собран", file=sys.stderr)
    for text in errors:
        print(f"  {text}", file=sys.stderr)
    return True
