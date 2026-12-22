#!/usr/bin/env python3
"""
Gera ``ecgsim_monolith.py`` na raiz do repositório.

    python scripts/build_ecgsim_monolith.py
"""
from __future__ import annotations

import re
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
OUT = ROOT / "ecgsim_monolith.py"

MONOLITH_HEADER = '''#!/usr/bin/env python3
"""
ECGsim — ficheiro monólito (gerado). Coloque na **raiz** do repositório.

- ``python ecgsim_monolith.py full`` — mesmo papel que ``python run.py full``
- ``python ecgsim_monolith.py workflow sync`` — metadados
- ``python ecgsim_monolith.py main`` — pipeline + dashboard
- ``streamlit run ecgsim_monolith.py`` — só interface Streamlit (resultados)

Regenerar após editar ``src/``::

    python scripts/build_ecgsim_monolith.py

MATLAB, ``matlab/``, pastas ``data_*``, ``analysis_export/``, etc. mantêm-se
iguais ao projeto multi-ficheiro; só o código Python foi fundido.
"""
from __future__ import annotations

import argparse
import atexit
import glob
import html
import io
import json
import logging
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
import warnings
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Iterator, List, Literal, Optional, Sequence, Tuple

import matplotlib.image as mpimg
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from scipy.io import loadmat, savemat
from scipy.signal import butter, filtfilt, find_peaks, savgol_filter
import streamlit as st

'''

GLUE_MONOLITH_ATTR = '''
# --- Monólito: proxies para antigos ``import srcpreprocess as pre`` / ``srcventricle_tri as vtri`` ---
class _MonolithAttr:
    __slots__ = ()

    def __getattr__(self, name: str):
        g = globals()
        if name not in g:
            raise AttributeError(name)
        return g[name]


vtri = _MonolithAttr()
_vt = vtri
'''

GLUE_PRE = '''
pre = _MonolithAttr()
_pre = pre
'''

BOOTSTRAP = '''
# --- Arranque: Streamlit ou CLI (run.py) ---
if _running_inside_streamlit():
    _streamlit_app_main()
elif __name__ == "__main__":
    raise SystemExit(ecgsim_run_main())
'''


def _read(name: str) -> str:
    return (SRC / name).read_text(encoding="utf-8")


def _read_run() -> str:
    return (ROOT / "run.py").read_text(encoding="utf-8")


def _strip_leading_future_and_shebang(text: str) -> str:
    t = text
    if t.startswith("#!"):
        t = re.sub(r"^#!.*\n", "", t, count=1)
    t = re.sub(r"^from __future__ import annotations\n", "", t, count=1, flags=re.MULTILINE)
    return t


def _patch_ecgsim_paths(text: str) -> str:
    return text.replace(
        "return Path(__file__).resolve().parent.parent",
        "return Path(__file__).resolve().parent  # monólito na raiz do repositório",
    )


def _patch_srcventricle_tri(text: str) -> str:
    return text.replace(
        "    from ecgsim_paths import repo_root_str\n\n    root = _norm_abs(project_root or repo_root_str())",
        "    root = _norm_abs(project_root or repo_root_str())",
    )


def _patch_srcpreprocess(text: str) -> str:
    return re.sub(r"^\s*import srcventricle_tri as _vt\s*\n", "", text, flags=re.MULTILINE)


def _patch_export_pdf_project_root(text: str) -> str:
    return text.replace(
        "def _project_root() -> str:\n    from ecgsim_paths import repo_root_str\n\n    return repo_root_str()",
        "def _project_root() -> str:\n    return repo_root_str()",
    )


def _patch_debug_project_root(text: str) -> str:
    return text.replace(
        "def _project_root() -> str:\n    from ecgsim_paths import repo_root_str\n\n    return repo_root_str()",
        "def _project_root() -> str:\n    return repo_root_str()",
    )


def _patch_run_debug_full_log(text: str) -> str:
    t = text.replace(
        "def _root() -> str:\n    from ecgsim_paths import repo_root_str\n\n    return repo_root_str()",
        "def _root() -> str:\n    return repo_root_str()",
    )
    t = t.replace(
        "        with redirect_stdout(s1), redirect_stderr(s1):\n            import srcventricle_tri as vtri\n\n            vtri.",
        "        with redirect_stdout(s1), redirect_stderr(s1):\n            vtri.",
    )
    t = t.replace(
        "        with redirect_stdout(s2), redirect_stderr(s2):\n            from refecg_io import sync_refecg_csvs_from_case\n\n            n = sync_refecg_csvs_from_case",
        "        with redirect_stdout(s2), redirect_stderr(s2):\n            n = sync_refecg_csvs_from_case",
    )
    t = t.replace(
        """        p = subprocess.run(
            [sys.executable, os.path.join(root, "src", "ecgsim_workflow.py"), "sync"],
            cwd=root,
            env={**os.environ, "ECGSIM_PROJECT_ROOT": root},
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )""",
        """        _old_argv = sys.argv[:]
        try:
            sys.argv = [_old_argv[0], "sync"]
            buf_wf = io.StringIO()
            with redirect_stdout(buf_wf), redirect_stderr(buf_wf):
                rc = ecgsim_workflow_main()
            out_wf = buf_wf.getvalue()
            p = subprocess.CompletedProcess(args=[], returncode=int(rc or 0), stdout=out_wf, stderr="")
        finally:
            sys.argv = _old_argv""",
    )
    t = t.replace(
        """        p2 = subprocess.run(
            [
                sys.executable,
                os.path.join(root, "src", "debug_ecgsim_pipeline.py"),
                "--json",
                json_path,
            ],
            cwd=root,
            env={**os.environ, "ECGSIM_PROJECT_ROOT": root},
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )""",
        """        _old_argv2 = sys.argv[:]
        try:
            sys.argv = [_old_argv2[0], "--json", json_path]
            buf_dbg = io.StringIO()
            with redirect_stdout(buf_dbg), redirect_stderr(buf_dbg):
                rc2 = ecgsim_debug_main()
            out_dbg = buf_dbg.getvalue()
            p2 = subprocess.CompletedProcess(args=[], returncode=int(rc2 or 0), stdout=out_dbg, stderr="")
        finally:
            sys.argv = _old_argv2""",
    )
    t = t.replace(
        """        with redirect_stdout(s3), redirect_stderr(s3):
            from srcanalysis import batch_analysis
            from srcpreprocess import batch_preprocess, configure_backend

            configure_backend()""",
        """        with redirect_stdout(s3), redirect_stderr(s3):
            configure_backend()""",
    )
    return t


def _patch_dashboard(text: str) -> str:
    t = text.replace(
        "import case_manager as case_mgr\n"
        "import deep_analysis as dana\n"
        "import ecgsim_import as eimp\n"
        "import srcpreprocess as pre\n"
        "import srcventricle_tri as vtri\n"
        "import teaching_explanations as teach_x\n"
        "from srcanalysis import (\n"
        "    _ds_to_numpy,\n"
        "    compare_activation_methods,\n"
        "    detect_activation,\n"
        "    robust_outlier_mask,\n"
        "    summarize_activation_deltas,\n"
        ")\n\n",
        "",
    )
    # Compatibilidade com versões antigas do dashboard (só pre/vtri/srcanalysis).
    t = t.replace(
        "import srcpreprocess as pre\nimport srcventricle_tri as vtri\nfrom srcanalysis import (\n    _ds_to_numpy,\n    compare_activation_methods,\n    detect_activation,\n    robust_outlier_mask,\n    summarize_activation_deltas,\n)\n\n",
        "",
    )
    t = t.replace(
        "def _dashboard_project_dir() -> str:\n    from ecgsim_paths import repo_root_str\n\n    return repo_root_str()",
        "def _dashboard_project_dir() -> str:\n    return repo_root_str()",
    )
    t = t.replace(
        "    from ecgsim_paths import repo_root_str\n\n    script_path = os.path.abspath(__file__)",
        "    script_path = os.path.abspath(__file__)",
    )
    # No monólito o arranque Streamlit fica só no final do ficheiro (BOOTSTRAP).
    # Remover o bloco do dashboard.py evita executar _streamlit_app_main() duas vezes
    # (StreamlitDuplicateElementKey nos widgets com a mesma key).
    t = re.sub(
        r"\nif _running_inside_streamlit\(\):\n    _streamlit_app_main\(\)\nelif __name__ == \"__main__\":\n    run_dashboard\(None\)\n?\s*$",
        "\n",
        t,
        flags=re.MULTILINE,
    )
    t = re.sub(
        r"\nif _running_inside_streamlit\(\):\n    _streamlit_app_main\(\)\n*\s*$",
        "\n",
        t,
        flags=re.MULTILINE,
    )
    return t


def _wrap_main_py(text: str) -> str:
    t = _strip_leading_future_and_shebang(text)
    t = t.replace("from ecgsim_paths import repo_root_str\n", "")
    t = t.replace("from ecgsim_run_log import run_log_path, start_run_log\n", "")
    t = t.replace("from refecg_io import sync_refecg_csvs_from_case\n", "")
    t = t.replace(
        """from srcpreprocess import (
    batch_preprocess,
    configure_backend,
    enforce_case_bound_raw_sources,
    ensure_aligned_mat_for_case,
    purge_non_case_files,
    refresh_data_raw_from_aligned_mat,
    require_ecgsim_case_dir,
    validate_data_raw_csv_batch,
)
""",
        "",
    )
    t = t.replace("from srcanalysis import batch_analysis\n", "")
    t = t.replace(
        'print("\\n=== DASHBOARD ===")\nfrom dashboard import run_dashboard\n\nrun_dashboard(PROC_DIR)\n',
        'print("\\n=== DASHBOARD ===")\nrun_dashboard(PROC_DIR)\n',
    )
    body = textwrap.dedent(t).strip() + "\n"
    return f"def ecgsim_main_pipeline() -> None:\n{textwrap.indent(body, '    ')}\n"


def _patch_ecgsim_workflow(text: str) -> str:
    t = text.replace("import srcpreprocess as _pre\n", "").replace("from ecgsim_paths import repo_root_str\n", "")
    t = t.replace("    from ecgsim_run_log import start_run_log\n\n    _lp = start_run_log", "    _lp = start_run_log")
    t = t.replace(
        "    if args.cmd == \"refecg-sync\":\n        from refecg_io import sync_refecg_csvs_from_project_root\n\n        return int(sync_refecg_csvs_from_project_root(_project_root()))",
        "    if args.cmd == \"refecg-sync\":\n        return int(sync_refecg_csvs_from_project_root(_project_root()))",
    )
    t = t.replace("def main() -> int:", "def ecgsim_workflow_main() -> int:", 1)
    t = re.sub(
        r"\nif __name__ == [\"']__main__[\"']:\n    raise SystemExit\(main\(\)\)\n?\s*$",
        "\n",
        t,
        flags=re.MULTILINE,
    )
    return t


def _patch_analysis_pa(text: str) -> str:
    t = text.replace("import srcpreprocess as pre\n", "").replace("from srcanalysis import detect_activation\n", "")
    t = t.replace("def main() -> int:", "def ecgsim_analysis_pa_main() -> int:", 1)
    t = re.sub(
        r"\nif __name__ == [\"']__main__[\"']:\n    raise SystemExit\(main\(\)\)\n?\s*$",
        "\n",
        t,
        flags=re.MULTILINE,
    )
    return t


def _patch_export_pdf(text: str) -> str:
    t = _patch_export_pdf_project_root(_strip_leading_future_and_shebang(text))
    t = t.replace("def main() -> int:", "def ecgsim_export_pdf_main() -> int:", 1)
    t = re.sub(
        r"\nif __name__ == [\"']__main__[\"']:\n    raise SystemExit\(main\(\)\)\n?\s*$",
        "\n",
        t,
        flags=re.MULTILINE,
    )
    return t


def _patch_debug_pipeline(text: str) -> str:
    t = _patch_debug_project_root(_strip_leading_future_and_shebang(text))
    t = t.replace("def main() -> int:", "def ecgsim_debug_main() -> int:", 1)
    t = re.sub(
        r"\nif __name__ == [\"']__main__[\"']:\n    raise SystemExit\(main\(\)\)\n?\s*$",
        "\n",
        t,
        flags=re.MULTILINE,
    )
    return t


def _patch_run_debug_full_finalize(text: str) -> str:
    t = _patch_run_debug_full_log(_strip_leading_future_and_shebang(text))
    t = t.replace("def main() -> int:", "def ecgsim_run_debug_full_main() -> int:", 1)
    t = re.sub(
        r"\nif __name__ == [\"']__main__[\"']:\n    raise SystemExit\(main\(\)\)\n?\s*$",
        "\n",
        t,
        flags=re.MULTILINE,
    )
    return t


def _patch_srcanalysis(text: str) -> str:
    return text.replace("import srcpreprocess as pre\n", "")


def _patch_run_py(text: str) -> str:
    t = _strip_leading_future_and_shebang(text)
    t = t.replace(
        "def _run_workflow(argv: list[str]) -> int:\n    wf = _src_dir() / \"ecgsim_workflow.py\"\n    return subprocess.call(_py_cmd() + [str(wf)] + argv, cwd=str(_repo_root()), env=_env_with_project_root())\n",
        "def _run_workflow(argv: list[str]) -> int:\n    old = sys.argv[:]\n    try:\n        sys.argv = [old[0]] + list(argv)\n        return int(ecgsim_workflow_main())\n    finally:\n        sys.argv = old\n",
    )
    t = t.replace(
        "def _try_print_valid_case(tmp_path: Path) -> int:\n    wf = _src_dir() / \"ecgsim_workflow.py\"\n    with open(tmp_path, \"w\", encoding=\"utf-8\") as out:\n        p = subprocess.run(\n            _py_cmd() + [str(wf), \"try-print-valid-case\"],\n            cwd=str(_repo_root()),\n            env=_env_with_project_root(),\n            stdout=out,\n            stderr=sys.stderr,\n        )\n    return int(p.returncode)\n",
        "def _try_print_valid_case(tmp_path: Path) -> int:\n    old = sys.argv[:]\n    try:\n        with open(tmp_path, \"w\", encoding=\"utf-8\") as out:\n            sys.argv = [old[0], \"try-print-valid-case\"]\n            with redirect_stdout(out), redirect_stderr(sys.stderr):\n                return int(ecgsim_workflow_main())\n    finally:\n        sys.argv = old\n",
    )
    t = t.replace(
        "def _wait_case(tmp_path: Path) -> int:\n    wf = _src_dir() / \"ecgsim_workflow.py\"\n    with open(tmp_path, \"w\", encoding=\"utf-8\") as out:\n        p = subprocess.run(\n            _py_cmd() + [str(wf), \"wait-case\"],\n            cwd=str(_repo_root()),\n            env=_env_with_project_root(),\n            stdout=out,\n            stderr=sys.stderr,\n        )\n    return int(p.returncode)\n",
        "def _wait_case(tmp_path: Path) -> int:\n    old = sys.argv[:]\n    try:\n        with open(tmp_path, \"w\", encoding=\"utf-8\") as out:\n            sys.argv = [old[0], \"wait-case\"]\n            with redirect_stdout(out), redirect_stderr(sys.stderr):\n                return int(ecgsim_workflow_main())\n    finally:\n        sys.argv = old\n",
    )
    t = t.replace(
        '    dash = str(_src_dir() / "dashboard.py")',
        "    dash = str(Path(__file__).resolve())",
    )
    t = t.replace(
        "def _ensure_src_on_path() -> None:\n    \"\"\"Permite importar módulos de ``src/`` quando ``run.py`` corre na raiz do repo.\"\"\"\n    sd = str(_src_dir())\n    if sd not in sys.path:\n        sys.path.insert(0, sd)\n",
        "def _ensure_src_on_path() -> None:\n    \"\"\"No-op no monólito (símbolos já estão neste ficheiro).\"\"\"\n    return None\n",
    )
    t = t.replace(
        "    _ensure_src_on_path()\n    try:\n        from srcpreprocess import ensure_aligned_mat_for_case\n    except ImportError as exc:\n        print(f'[ERRO] Não foi possível importar srcpreprocess: {exc}')\n        return 1\n    try:\n        ensure_aligned_mat_for_case(str(root), case_dir)",
        "    _ensure_src_on_path()\n    try:\n        ensure_aligned_mat_for_case(str(root), case_dir)",
    )
    t = t.replace(
        "    print(\"=== Análise TMP vs ECG (analysis_pa_ecg.py) ===\")\n    pa = subprocess.run(\n        _py_cmd() + [str(_src_dir() / \"analysis_pa_ecg.py\"), \"--mat\", str(mat_path), \"--sensitivity\"],\n        cwd=str(root),\n        env=_env_with_project_root(),\n    )\n    if pa.returncode != 0:",
        "    print(\"=== Análise TMP vs ECG (analysis_pa_ecg.py) ===\")\n    _oa = sys.argv[:]\n    try:\n        sys.argv = [_oa[0], \"--mat\", str(mat_path), \"--sensitivity\"]\n        pa_rc = int(ecgsim_analysis_pa_main())\n    finally:\n        sys.argv = _oa\n    if pa_rc != 0:",
    )
    t = t.replace("        print(\"\\n[ERRO] analysis_pa_ecg.py falhou.\\n\")\n        return 1", "        print(\"\\n[ERRO] analysis_pa_ecg falhou.\\n\")\n        return 1")
    t = t.replace(
        "    print(\"=== ECGsim: main.py (pré-processamento, análise, dashboard) ===\")\n    mp = subprocess.run(\n        _py_cmd() + [str(_src_dir() / \"main.py\")],\n        cwd=str(root),\n        env=_env_with_project_root(),\n    )\n    if mp.returncode != 0:\n        print(\"\\n[ERRO] main.py falhou.\\n\")\n        return 1",
        "    print(\"=== ECGsim: main (pré-processamento, análise, dashboard) ===\")\n    try:\n        ecgsim_main_pipeline()\n    except SystemExit as exc:\n        code = exc.code\n        if code not in (0, None):\n            print(\"\\n[ERRO] main falhou.\\n\")\n            return int(code) if isinstance(code, int) else 1\n    except Exception:\n        raise\n",
    )
    t = t.replace(
        '    print(" Dashboard de resultados: porta 8501 (streamlit run src/dashboard.py).")',
        '    print(" Dashboard de resultados: porta 8501 (streamlit run ecgsim_monolith.py).")',
    )
    t = t.replace(
        "def cmd_matlab_export() -> int:\n    _ensure_src_on_path()\n    try:\n        from srcpreprocess import require_ecgsim_case_dir\n    except ImportError as exc:\n        print(f'[ERRO] Não foi possível importar srcpreprocess: {exc}')\n        return 1\n    try:",
        "def cmd_matlab_export() -> int:\n    _ensure_src_on_path()\n    try:",
    )
    t = t.replace(
        "def cmd_analysis_pa_ecg() -> int:\n    root = _repo_root()\n    _ensure_src_on_path()\n    try:\n        from srcpreprocess import ensure_aligned_mat_for_case, require_ecgsim_case_dir\n    except ImportError as exc:\n        print(f'[ERRO] Não foi possível importar srcpreprocess: {exc}')\n        return 1\n    try:",
        "def cmd_analysis_pa_ecg() -> int:\n    root = _repo_root()\n    _ensure_src_on_path()\n    try:",
    )
    t = t.replace(
        "    mat = root / \"analysis_export\" / \"ecgsim_aligned.mat\"\n    return subprocess.call(\n        _py_cmd() + [str(_src_dir() / \"analysis_pa_ecg.py\"), \"--mat\", str(mat), \"--sensitivity\"],\n        cwd=str(root),\n        env=_env_with_project_root(),\n    )",
        "    mat = root / \"analysis_export\" / \"ecgsim_aligned.mat\"\n    _oa = sys.argv[:]\n    try:\n        sys.argv = [_oa[0], \"--mat\", str(mat), \"--sensitivity\"]\n        return int(ecgsim_analysis_pa_main())\n    finally:\n        sys.argv = _oa",
    )
    t = t.replace(
        "def cmd_main() -> int:\n    return subprocess.call(_py_cmd() + [str(_src_dir() / \"main.py\")], cwd=str(_repo_root()), env=_env_with_project_root())",
        "def cmd_main() -> int:\n    try:\n        ecgsim_main_pipeline()\n    except SystemExit as exc:\n        return int(exc.code) if isinstance(exc.code, int) else 1\n    return 0",
    )
    t = t.replace("def main() -> int:", "def ecgsim_run_main() -> int:", 1)
    t = re.sub(
        r"\nif __name__ == [\"']__main__[\"']:\n    raise SystemExit\(main\(\)\)\n?\s*$",
        "\n",
        t,
        flags=re.MULTILINE,
    )
    return t


def _remove_paren_from_imports(text: str, module: str) -> str:
    """Remove ``from module import ( ... )`` blocos (monólito já tem os símbolos)."""
    pattern = re.compile(rf"(?m)^(?P<ind>\s*)from {re.escape(module)} import \(\s*$")
    while True:
        m = pattern.search(text)
        if not m:
            return text
        pos = m.start()
        p0 = m.end() - 1
        if text[p0] != "(":
            return text
        depth = 1
        i = p0 + 1
        while i < len(text):
            c = text[i]
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    j = i + 1
                    while j < len(text) and text[j] in " \t\r":
                        j += 1
                    if j < len(text) and text[j] == "\n":
                        j += 1
                    text = text[:pos] + text[j:]
                    break
            i += 1
        else:
            return text


def _purge_lazy_internal_imports(text: str) -> str:
    t = re.sub(r"(?m)^\s*import case_manager as \w+\s*\n", "", text)
    t = re.sub(r"(?m)^\s*import deep_analysis as \w+\s*\n", "", t)
    t = re.sub(r"(?m)^\s*import ecgsim_import as \w+\s*\n", "", t)
    t = re.sub(r"(?m)^\s*import teaching_explanations as \w+\s*\n", "", t)
    t = re.sub(r"(?m)^\s*import srcventricle_tri as \w+\s*\n", "", t)
    t = re.sub(r"(?m)^\s*import srcpreprocess as \w+\s*\n", "", t)
    t = re.sub(r"(?m)^\s*from refecg_io import .*\n", "", t)
    t = re.sub(r"(?m)^\s*from srcpreprocess import [^\n]+\n", "", t)
    t = _remove_paren_from_imports(t, "srcanalysis")
    t = _remove_paren_from_imports(t, "srcpreprocess")
    t = re.sub(r"(?m)^\s*from srcanalysis import [^\n]+\n", "", t)
    return t


def _patch_ecgsim_run_log_datetime(text: str) -> str:
    """Evita colidir com ``from datetime import datetime`` noutros blocos do monólito."""
    t = text.replace("import datetime\n", "import datetime as _dtmod\n")
    return t.replace("datetime.datetime", "_dtmod.datetime")


def _purge_ecgsim_paths_imports(text: str) -> str:
    """Remove linhas ``from ecgsim_paths import …`` (símbolos já estão no monólito)."""
    t = re.sub(
        r"^from ecgsim_paths import repo_root_str as _repo_root_str\s*\n",
        "",
        text,
        flags=re.MULTILINE,
    )
    t = t.replace("_repo_root_str()", "repo_root_str()")
    t = re.sub(r"^\s*from ecgsim_paths import repo_root_str\s*\n", "", t, flags=re.MULTILINE)
    return t


def _dedupe_future_imports(text: str) -> str:
    """Mantém só a primeira linha ``from __future__ import annotations`` (exigência do Python)."""
    lines = text.splitlines(keepends=True)
    out: list[str] = []
    seen = False
    for line in lines:
        if line.strip().startswith("from __future__ import annotations"):
            if not seen:
                out.append("from __future__ import annotations\n")
                seen = True
            continue
        out.append(line)
    return "".join(out)


def build() -> str:
    parts: list[str] = [MONOLITH_HEADER]
    parts.append("\n# ========== ecgsim_paths.py ==========\n")
    parts.append(_patch_ecgsim_paths(_strip_leading_future_and_shebang(_read("ecgsim_paths.py"))))
    parts.append("\n# ========== ecgsim_run_log.py ==========\n")
    parts.append(_patch_ecgsim_run_log_datetime(_strip_leading_future_and_shebang(_read("ecgsim_run_log.py"))))
    parts.append("\n# ========== refecg_io.py ==========\n")
    parts.append(_strip_leading_future_and_shebang(_read("refecg_io.py")))
    parts.append("\n# ========== srcventricle_tri.py ==========\n")
    parts.append(_patch_srcventricle_tri(_strip_leading_future_and_shebang(_read("srcventricle_tri.py"))))
    parts.append(GLUE_MONOLITH_ATTR)
    parts.append("\n# ========== srcpreprocess.py ==========\n")
    parts.append(_patch_srcpreprocess(_strip_leading_future_and_shebang(_read("srcpreprocess.py"))))
    parts.append(GLUE_PRE)
    parts.append("\n# ========== srcanalysis.py ==========\n")
    parts.append(_patch_srcanalysis(_strip_leading_future_and_shebang(_read("srcanalysis.py"))))
    parts.append("\n# ========== analysis_pa_ecg.py ==========\n")
    parts.append(_patch_analysis_pa(_read("analysis_pa_ecg.py")))
    parts.append("\n# ========== export_pipeline_layout_pdf.py ==========\n")
    parts.append(_patch_export_pdf(_read("export_pipeline_layout_pdf.py")))
    parts.append("\n# ========== debug_ecgsim_pipeline.py ==========\n")
    parts.append(_patch_debug_pipeline(_read("debug_ecgsim_pipeline.py")))
    parts.append("\n# ========== run_debug_full_log.py ==========\n")
    parts.append(_patch_run_debug_full_finalize(_read("run_debug_full_log.py")))
    parts.append("\n# ========== ecgsim_import.py ==========\n")
    parts.append(_strip_leading_future_and_shebang(_read("ecgsim_import.py")))
    parts.append("\n# ========== case_manager.py ==========\n")
    parts.append(_strip_leading_future_and_shebang(_read("case_manager.py")))
    parts.append("\n# ========== deep_analysis.py ==========\n")
    parts.append(_strip_leading_future_and_shebang(_read("deep_analysis.py")))
    parts.append("\n# ========== teaching_explanations.py ==========\n")
    parts.append(_strip_leading_future_and_shebang(_read("teaching_explanations.py")))
    parts.append(
        "\n# --- Monólito: aliases usados pelo dashboard (import purgado) ---\n"
        "case_mgr = _MonolithAttr()\n"
        "dana = _MonolithAttr()\n"
        "eimp = _MonolithAttr()\n"
        "teach_x = _MonolithAttr()\n"
    )
    parts.append("\n# ========== dashboard.py ==========\n")
    parts.append(_patch_dashboard(_read("dashboard.py")))
    parts.append("\n# ========== main.py (ecgsim_main_pipeline) ==========\n")
    parts.append(_wrap_main_py(_read("main.py")))
    parts.append("\n# ========== ecgsim_workflow.py ==========\n")
    parts.append(_patch_ecgsim_workflow(_read("ecgsim_workflow.py")))
    parts.append("\n# ========== run.py (ecgsim_run_main) ==========\n")
    parts.append(_patch_run_py(_read_run()))
    parts.append(BOOTSTRAP)
    raw = "".join(parts)
    raw = _purge_ecgsim_paths_imports(raw)
    raw = _purge_lazy_internal_imports(raw)
    return _dedupe_future_imports(raw)


def main() -> None:
    text = build()
    OUT.write_text(text, encoding="utf-8", newline="\n")
    print(f"Escrito: {OUT} ({len(text.splitlines())} linhas)")


if __name__ == "__main__":
    main()
