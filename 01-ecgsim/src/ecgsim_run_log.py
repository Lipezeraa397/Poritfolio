"""
Registo de execução: um ficheiro .log novo por arranque do processo Python,
com cópia de tudo o que vai para stdout e stderr (prints, avisos, tracebacks).

Diretório: `logs/` na raiz do projeto (ou ECGSIM_RUN_LOG_DIR).
Desativar: ECGSIM_DISABLE_RUN_LOG=1
"""

from __future__ import annotations

import atexit
import datetime
import os
import sys
from typing import Optional, TextIO

_LOG_PATH: Optional[str] = None
_LOG_FP: Optional[TextIO] = None
_ORIG_STDOUT: Optional[TextIO] = None
_ORIG_STDERR: Optional[TextIO] = None
_RESTORED = False


class _TeeTextIO:
    """Escreve no stream original e no ficheiro de log."""

    __slots__ = ("_primary", "_log")

    def __init__(self, primary: TextIO, log_fp: TextIO) -> None:
        self._primary = primary
        self._log = log_fp

    def write(self, data: str) -> int:
        n = 0
        try:
            n = self._primary.write(data)
        except Exception:
            pass
        try:
            self._log.write(data)
            self._log.flush()
        except Exception:
            pass
        return n

    def flush(self) -> None:
        try:
            self._primary.flush()
        except Exception:
            pass
        try:
            self._log.flush()
        except Exception:
            pass

    def fileno(self) -> int:
        return self._primary.fileno()

    def isatty(self) -> bool:
        try:
            return self._primary.isatty()
        except Exception:
            return False

    def __getattr__(self, name: str):
        return getattr(self._primary, name)


def _restore_streams() -> None:
    global _RESTORED
    if _RESTORED:
        return
    _RESTORED = True
    if _ORIG_STDOUT is not None:
        sys.stdout = _ORIG_STDOUT
    if _ORIG_STDERR is not None:
        sys.stderr = _ORIG_STDERR
    global _LOG_FP
    if _LOG_FP is not None:
        try:
            _LOG_FP.flush()
            _LOG_FP.close()
        except Exception:
            pass
        _LOG_FP = None


def run_log_path() -> Optional[str]:
    """Caminho absoluto do .log desta execução, ou None se o registo não foi iniciado."""
    return _LOG_PATH


def start_run_log(project_root: str, script_tag: str = "run") -> str:
    """
    Abre um novo ficheiro em `logs/` e duplica stdout/stderr para esse ficheiro.

    Devolve o caminho absoluto do .log, ou string vazia se desativado ou se já
    existir registo neste processo.
    """
    global _LOG_PATH, _LOG_FP, _ORIG_STDOUT, _ORIG_STDERR, _RESTORED

    if os.environ.get("ECGSIM_DISABLE_RUN_LOG", "").strip() == "1":
        return ""
    if _LOG_PATH is not None:
        return _LOG_PATH

    root = os.path.abspath(project_root)
    raw_dir = os.environ.get("ECGSIM_RUN_LOG_DIR", "").strip()
    log_dir = os.path.abspath(os.path.expanduser(raw_dir)) if raw_dir else os.path.join(root, "logs")
    try:
        os.makedirs(log_dir, exist_ok=True)
    except OSError:
        return ""

    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    safe = "".join(c if (c.isalnum() or c in "-_") else "_" for c in (script_tag or "run"))[:48]
    fname = f"run_{stamp}_{safe}.log"
    path = os.path.join(log_dir, fname)

    try:
        fp = open(path, "w", encoding="utf-8", errors="replace", newline="\n")
    except OSError:
        return ""

    _ORIG_STDOUT = sys.stdout
    _ORIG_STDERR = sys.stderr
    _LOG_FP = fp
    _LOG_PATH = os.path.abspath(path)
    _RESTORED = False

    header = (
        f"=== ECGsim run log ===\n"
        f"Ficheiro: {_LOG_PATH}\n"
        f"Início (local): {datetime.datetime.now().isoformat(timespec='seconds')}\n"
        f"CWD: {os.getcwd()}\n"
        f"argv: {sys.argv}\n"
        f"Python: {sys.version}\n"
        f"{'=' * 60}\n\n"
    )
    fp.write(header)
    fp.flush()

    sys.stdout = _TeeTextIO(_ORIG_STDOUT, fp)
    sys.stderr = _TeeTextIO(_ORIG_STDERR, fp)

    atexit.register(_restore_streams)
    return _LOG_PATH
