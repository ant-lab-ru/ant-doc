from __future__ import annotations

from pathlib import Path

import yaml


class DescriptionError(Exception):
    def __init__(self, errors: list):
        super().__init__("; ".join(errors))
        self.errors = errors


class _UniqueKeyLoader(yaml.SafeLoader):
    pass


def _mapping_with_unique_keys(loader, node, deep=False):
    seen = set()
    for key_node, _ in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in seen:
            raise yaml.constructor.ConstructorError(None, None, f"ключ «{key}» повторяется", key_node.start_mark)
        seen.add(key)
    return loader.construct_mapping(node, deep)


_UniqueKeyLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _mapping_with_unique_keys)


def read_yaml(path: Path):
    try:
        return yaml.load(path.read_text(encoding="utf-8"), Loader=_UniqueKeyLoader)
    except FileNotFoundError:
        raise DescriptionError(["файл не найден"]) from None
    except UnicodeDecodeError:
        raise DescriptionError(["файл не в кодировке UTF-8"]) from None
    except (yaml.YAMLError, TypeError) as error:
        mark = getattr(error, "problem_mark", None)
        where = f"строка {mark.line + 1}: " if mark else ""
        raise DescriptionError([f"не читается как YAML: {where}{getattr(error, 'problem', None) or error}"]) from None
