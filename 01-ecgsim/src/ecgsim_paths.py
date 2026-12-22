"""Raiz do repositório (pasta acima de `src/`). Usar em todo o código em `src/`."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def repo_root_str() -> str:
    return str(repo_root())
