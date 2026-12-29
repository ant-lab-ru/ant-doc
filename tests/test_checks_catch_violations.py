import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
VIOLATIONS = {
    "А3 короче на 1 мм": ("sheet/frame.py", '"А3": (420, 297)', '"А3": (419, 297)', "2_301"),
    "левое поле 19 мм": ("sheet/frame.py", "sheet.rect(20, 5, w - 25, h - 10, THICK)",
                         "sheet.rect(19, 5, w - 24, h - 10, THICK)", "2_104"),
    "графа «Масса» шире на 1 мм": ("sheet/frame.py", "for x in (150, 167):", "for x in (150, 168):", "2_104"),
    "графа 25 прижата к верху листа": ("sheet/frame.py", "y = h - 5 - FIRST_USE_TOP_ABOVE_FRAME_BOTTOM", "y = 5",
                                       "2_104"),
    "обозначение в графе 26 не повёрнуто": ("sheet/frame.py", "size=size, rotate=180)", "size=size)", "2_104"),
    "основная линия 0,4 мм": ("geometry/shapes.py", "THICK = 0.7", "THICK = 0.4", "2_303"),
    "тонкая линия толще половины основной": ("geometry/shapes.py", "THIN = 0.3", "THIN = 0.4", "2_303"),
    "текст 3 мм вместо 3,5": ("font/sizes.py", "TEXT_SIZE = 3.5", "TEXT_SIZE = 3", "2_304"),
    "прописная буква ниже на 5 %": ("font/font.py", "return gost_size / self._capital_height",
                                    "return gost_size / self._capital_height * 0.95", "2_304"),
    "слияние линий не проверяется": ("eskd/structure_e1/draw.py", "    if crowded:\n", "    if False:\n", "2_701"),
    "стрелки в обратную сторону": ("render/typst.py", "return [tip, (base_x", "return [tail, (base_x", "2_702"),
}


@pytest.mark.parametrize("violation", VIOLATIONS)
def test_violation_is_caught(tmp_path, violation):
    file, right, wrong, check = VIOLATIONS[violation]
    shutil.copytree(ROOT / "src", tmp_path / "src")
    spoiled = tmp_path / "src" / "ant_doc" / file
    text = spoiled.read_text(encoding="utf-8")
    assert text.count(right) == 1
    spoiled.write_text(text.replace(right, wrong), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", "tests/gost", "-k", check],
        cwd=ROOT, env={**os.environ, "PYTHONPATH": str(tmp_path / "src")}, capture_output=True, text=True)
    assert result.returncode == 1 and "AssertionError" in result.stdout
