from __future__ import annotations

import importlib.util
from collections.abc import Callable
from pathlib import Path
from typing import cast


def load_guard_check(script_name: str, function_name: str) -> Callable[[Path], list[str]]:
    path = Path(__file__).resolve().parents[3] / "scripts" / script_name
    spec = importlib.util.spec_from_file_location(Path(script_name).stem, path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return cast(Callable[[Path], list[str]], getattr(module, function_name))
