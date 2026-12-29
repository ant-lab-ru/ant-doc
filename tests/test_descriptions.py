import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
GENERATED = {"__pycache__", ".pytest_cache", ".ruff_cache"}
FOLDERS = sorted({file.parent for top in ("src", "tests", "tools", "docs") for file in (ROOT / top).rglob("*")
                  if file.is_file() and not GENERATED & set(file.parts) and ".egg-info" not in str(file)})


def checks() -> list[str]:
    return sorted(node.name for file in (ROOT / "tests").rglob("test_*.py")
                  for node in ast.parse(file.read_text(encoding="utf-8")).body
                  if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"))


def test_every_check_is_described():
    described = (ROOT / "tests" / "README.md").read_text(encoding="utf-8")
    assert [name for name in checks() if f"`{name}`" not in described] == []


@pytest.mark.parametrize("folder", FOLDERS, ids=lambda folder: str(folder.relative_to(ROOT)))
def test_every_file_is_described(folder):
    described = (folder / "README.md").read_text(encoding="utf-8")
    hidden_or_generated = {"README.md", ".DS_Store"} | GENERATED
    names = [item.name for item in folder.iterdir()
             if item.name not in hidden_or_generated and not item.name.endswith(".egg-info")]
    assert [name for name in names if f"`{name}`" not in described] == []
