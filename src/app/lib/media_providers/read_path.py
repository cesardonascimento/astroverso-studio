import re
from typing import Any

SEGMENT = re.compile(r"^([^\[\]]*)((?:\[[^\]]+\])*)$")
SELECTOR = re.compile(r"\[([^\]]+)\]")
BEST_LIMIT = 1920


def read_path(data: Any, path: str) -> Any:
    current = data
    for segment in path.split(".") if path else []:
        match = SEGMENT.match(segment)
        if not match:
            return None
        name, selectors = match.groups()
        if name:
            current = current.get(name) if isinstance(current, dict) else None
        for selector in SELECTOR.findall(selectors):
            current = _select(current, selector)
        if current is None:
            return None
    return current


def _select(items: Any, selector: str) -> Any:
    if isinstance(items, dict) and selector in ("first", "best", "smallest"):
        items = list(items.values())
    if not isinstance(items, list) or not items:
        return None
    if selector == "first":
        return items[0]
    if selector == "best":
        return _best(items)
    if selector == "smallest":
        return _smallest(items)
    if selector.lstrip("-").isdigit():
        index = int(selector)
        return items[index] if -len(items) <= index < len(items) else None
    return None


def _best(items: list) -> Any:
    sized = [item for item in items if isinstance(item, dict) and _size(item)]
    if not sized:
        return items[0]
    fitting = [item for item in sized if max(_size(item)) <= BEST_LIMIT]
    if fitting:
        return max(fitting, key=lambda item: _size(item)[0] * _size(item)[1])
    return min(sized, key=lambda item: _size(item)[0] * _size(item)[1])


def _smallest(items: list) -> Any:
    sized = [item for item in items if isinstance(item, dict) and _size(item)]
    if not sized:
        return items[0]
    return min(sized, key=lambda item: _size(item)[0] * _size(item)[1])


def _size(item: dict) -> tuple[int, int] | None:
    width, height = item.get("width"), item.get("height")
    if isinstance(width, int) and isinstance(height, int):
        return width, height
    return None
