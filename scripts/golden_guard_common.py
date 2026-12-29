"""Shared Python loader for the golden guard scripts."""

import ast
from pathlib import Path


def load_python_tree(
    path: Path, relative: Path
) -> tuple[ast.Module | None, str | None]:
    """Return the parsed tree, or a clear error message when parsing fails."""
    try:
        text = path.read_text(encoding="utf-8")
        return ast.parse(text, filename=str(relative)), None
    except (OSError, UnicodeDecodeError) as error:
        return None, f"{relative}: cannot read Python file: {error}"
    except SyntaxError as error:
        if error.lineno is None:
            location = "unknown line"
        else:
            location = f"line {error.lineno}"
        if error.offset is not None:
            location += f", column {error.offset}"
        return None, f"{relative}: invalid Python: {location}: {error.msg}"
