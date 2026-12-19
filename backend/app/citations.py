import re

_MARKER = re.compile(r"\[(\d{1,2})\]")


def check_citations(draft: str, source_count: int) -> tuple[list[int], list[int]]:
    """Split the [n] markers in a draft into (valid, pointing at no source), each de-duplicated."""
    found = dict.fromkeys(int(m) for m in _MARKER.findall(draft))
    valid = [n for n in found if 1 <= n <= source_count]
    return valid, [n for n in found if n not in valid]
