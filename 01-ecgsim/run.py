#!/usr/bin/env python3
"""
Arranque único na raiz do repositório: pipeline ECGsim ou delegação para subcomandos.

  python run.py full              # pipeline completo (ex.: antigo executar.bat)
  python run.py workflow sync     # igual a: python -m … / ecgsim_workflow.py sync
  python run.py matlab-export
  python run.py analysis-pa-ecg
  python run.py main
  python run.py dashboard-setup   # só Streamlit 8502 (modo configuração)

``full`` e ``analysis-pa-ecg`` garantem ``analysis_export/ecgsim_aligned.mat`` para o caso
atual (invocam ``matlab/batch_export.m`` só se necessário — mesma lógica que ``src/main.py``).

``main`` também chama essa garantia e limpa ``data_raw/`` / ``data_processed/`` para manter
apenas CSVs do caso (``ecgsim_aligned_lead_*.csv`` e ``refecg_*.csv``).

Variáveis de ambiente: ECGSIM_CASE_DIR, ECGSIM_SKIP_DASHBOARD_SETUP, ECGSIM_NO_PAUSE,
ECGSIM_PAUSE, ECGSIM_PROJECT_ROOT (definido automaticamente para subprocessos).
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def _repo_root() -> Path:
    return Path(__file__).resolve().parent


def _src_dir() -> Path:
    return _repo_root() / "src"


def _ensure_src_on_path() -> None:
    """Permite importar módulos de ``src/`` quando ``run.py`` corre na raiz do repo."""
    sd = str(_src_dir())
    if sd not in sys.path:
        sys.path.insert(0, sd)


def _win_utf8_console() -> None:
    if sys.platform == "win32":
        for stream in (sys.stdout, sys.stderr):
            if stream is not None and hasattr(stream, "reconfigure"):
                try:
                    stream.reconfigure(encoding="utf-8", errors="replace")
                except (OSError, ValueError, AttributeError):
                    pass


def _py_cmd() -> list[str]:
    return [sys.executable]


def _env_with_project_root() -> dict[str, str]:
    e = {k: str(v) for k, v in os.environ.items()}
    e["ECGSIM_PROJECT_ROOT"] = str(_repo_root())
    e.setdefault("PYTHONUTF8", "1")
    e.setdefault("PYTHONIOENCODING", "utf-8")
    return e


def _run_workflow(argv: list[str]) -> int:
    wf = _src_dir() / "ecgsim_workflow.py"
    return subprocess.call(_py_cmd() + [str(wf)] + argv, cwd=str(_repo_root()), env=_env_with_project_root())


def _try_print_valid_case(tmp_path: Path) -> int:
    wf = _src_dir() / "ecgsim_workflow.py"
    with open(tmp_path, "w", encoding="utf-8") as out:
        p = subprocess.run(
            _py_cmd() + [str(wf), "try-print-valid-case"],
            cwd=str(_repo_root()),
            env=_env_with_project_root(),
            stdout=out,
            stderr=sys.stderr,
        )
    return int(p.returncode)


def _wait_case(tmp_path: Path) -> int:
    wf = _src_dir() / "ecgsim_workflow.py"
    with open(tmp_path, "w", encoding="utf-8") as out:
        p = subprocess.run(
            _py_cmd() + [str(wf), "wait-case"],
            cwd=str(_repo_root()),
            env=_env_with_project_root(),
            stdout=out,
            stderr=sys.stderr,
        )
    return int(p.returncode)


def _start_dashboard_setup_8502() -> None:
    root = str(_repo_root())
    dash = str(_src_dir() / "dashboard.py")
    env = _env_with_project_root()
    env["ECGSIM_SETUP_MODE"] = "1"
    cmd = [
        sys.executable,
        "-m",
        "streamlit",
        "run",
        dash,
        "--server.port",
        "8502",
        "--browser.gatherUsageStats",
        "false",
    ]
    if sys.platform == "win32":
        creationflags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
        subprocess.Popen(cmd, cwd=root, env=env, creationflags=creationflags)
    else:
        subprocess.Popen(cmd, cwd=root, env=env, start_new_session=True)


def _read_first_line(path: Path) -> str:
    if not path.is_file():
        return ""
    try:
        with path.open(encoding="utf-8") as fh:
            for line in fh:
                s = line.strip()
                if s and not s.startswith("#"):
                    return s
    except OSError:
        return ""
    return ""


def _validate_case_dir(case_dir: str) -> None:
    p = Path(case_dir)
    if not (p / "model").is_dir():
        raise SystemExit(f'[ERRO] Falta pasta "model" em:\n  {case_dir}')
    if not (p / "ecgs").is_dir():
        raise SystemExit(f'[ERRO] Falta pasta "ecgs" em:\n  {case_dir}')
    us = p / "ventricular_beats" / "beat1" / "user.source"
    if not us.is_file():
        raise SystemExit(f"[ERRO] Export incompleto: falta {us}\n  Pasta: {case_dir}")
    ref = list((p / "ecgs").glob("*.refECG"))
    if not ref:
        raise SystemExit(f"[ERRO] Falta pelo menos um .refECG em ecgs\\\n  Pasta: {case_dir}")


def cmd_full() -> int:
    _win_utf8_console()
    root = _repo_root()
    req = root / "requirements.txt"
    print("=== Dependências Python (pip install -r requirements.txt) ===")
    r = subprocess.run(
        _py_cmd() + ["-m", "pip", "install", "-r", str(req), "--disable-pip-version-check"],
        cwd=str(root),
        env=_env_with_project_root(),
    )
    if r.returncode != 0:
        print("\n[AVISO] pip install terminou com erro. A continuar o pipeline...\n")

    tmp = Path(tempfile.gettempdir()) / "ecgsim_batch_case_path.txt"
    try:
        tmp.unlink(missing_ok=True)
    except OSError:
        pass

    tryret = _try_print_valid_case(tmp)
    if tryret == 1:
        print(
            "\n[ERRO] Caso ECGsim não resolvido. Com ECGSIM_SKIP_DASHBOARD_SETUP=1 defina "
            "ECGSIM_CASE_DIR ou ecgsim_case_dir.txt com export mínimo ECGsim 3.x.\n"
        )
        return 1

    if tryret == 3:
        print("\n=== Dashboard de configuração (Streamlit, porta 8502) ===")
        print("Abriu-se outra janela/consola com o Streamlit. Mantenha esta janela aberta.")
        print("URL: http://localhost:8502\n")
        _start_dashboard_setup_8502()
        print("Aguarde o browser; use «Guardar pasta no projeto» no painel.\n")
        time.sleep(12)
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        wc = _wait_case(tmp)
        if wc != 0:
            print("\n[ERRO] wait-case: tempo esgotado ou export incompleto.\n")
            return 1

    if not tmp.is_file():
        print("[ERRO] Não foi possível obter o caminho do caso (ficheiro temporário em falta).")
        return 1
    case_dir = _read_first_line(tmp).strip()
    try:
        tmp.unlink(missing_ok=True)
    except OSError:
        pass
    if not case_dir:
        print("[ERRO] ECGSIM_CASE_DIR vazia após resolução do caso.")
        return 1
    os.environ["ECGSIM_CASE_DIR"] = case_dir
    _validate_case_dir(case_dir)
    print("[ECGsim] Pasta do caso (MATLAB readECGsim / export_ecgsim_aligned):")
    print(f"  {case_dir}\n")

    mat_path = root / "analysis_export" / "ecgsim_aligned.mat"
    _ensure_src_on_path()
    try:
        from srcpreprocess import ensure_aligned_mat_for_case
    except ImportError as exc:
        print(f'[ERRO] Não foi possível importar srcpreprocess: {exc}')
        return 1
    try:
        ensure_aligned_mat_for_case(str(root), case_dir)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    print("=== Análise TMP vs ECG (analysis_pa_ecg.py) ===")
    pa = subprocess.run(
        _py_cmd() + [str(_src_dir() / "analysis_pa_ecg.py"), "--mat", str(mat_path), "--sensitivity"],
        cwd=str(root),
        env=_env_with_project_root(),
    )
    if pa.returncode != 0:
        print("\n[ERRO] analysis_pa_ecg.py falhou.\n")
        return 1

    print("=== ECGsim: metadados (ecgsim_workflow.py sync) ===")
    if _run_workflow(["sync"]) != 0:
        print("\n[ERRO] ecgsim_workflow.py sync falhou.\n")
        return 1

    print("=== ECGsim: main.py (pré-processamento, análise, dashboard) ===")
    mp = subprocess.run(
        _py_cmd() + [str(_src_dir() / "main.py")],
        cwd=str(root),
        env=_env_with_project_root(),
    )
    if mp.returncode != 0:
        print("\n[ERRO] main.py falhou.\n")
        return 1

    print("\n" + "=" * 77)
    print(" Pipeline concluído com sucesso.")
    print(" Dashboard de resultados: porta 8501 (streamlit run src/dashboard.py).")
    print("=" * 77 + "\n")

    if os.environ.get("ECGSIM_NO_PAUSE", "").strip().lower() != "1":
        input("Prima Enter para fechar esta janela. ")
    if os.environ.get("ECGSIM_PAUSE", "").strip() == "1":
        input("Pausa extra (ECGSIM_PAUSE=1). Enter para continuar. ")
    return 0


def cmd_matlab_export() -> int:
    _ensure_src_on_path()
    try:
        from srcpreprocess import require_ecgsim_case_dir
    except ImportError as exc:
        print(f'[ERRO] Não foi possível importar srcpreprocess: {exc}')
        return 1
    try:
        case_dir = require_ecgsim_case_dir()
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    os.environ["ECGSIM_CASE_DIR"] = case_dir

    matlab = shutil.which("matlab")
    if not matlab:
        print('[ERRO] "matlab" não está no PATH.')
        return 1
    batch = (
        "try, run(fullfile(getenv('ECGSIM_PROJECT_ROOT'),'matlab','batch_export.m'));"
        "catch ME, disp(getReport(ME,'extended')); exit(1); end; exit(0);"
    )
    return subprocess.call(
        [matlab, "-batch", batch],
        cwd=str(_repo_root()),
        env=_env_with_project_root(),
    )


def cmd_analysis_pa_ecg() -> int:
    root = _repo_root()
    _ensure_src_on_path()
    try:
        from srcpreprocess import ensure_aligned_mat_for_case, require_ecgsim_case_dir
    except ImportError as exc:
        print(f'[ERRO] Não foi possível importar srcpreprocess: {exc}')
        return 1
    try:
        case_dir = require_ecgsim_case_dir()
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    os.environ["ECGSIM_CASE_DIR"] = case_dir
    try:
        ensure_aligned_mat_for_case(str(root), case_dir)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    mat = root / "analysis_export" / "ecgsim_aligned.mat"
    return subprocess.call(
        _py_cmd() + [str(_src_dir() / "analysis_pa_ecg.py"), "--mat", str(mat), "--sensitivity"],
        cwd=str(root),
        env=_env_with_project_root(),
    )


def cmd_main() -> int:
    return subprocess.call(_py_cmd() + [str(_src_dir() / "main.py")], cwd=str(_repo_root()), env=_env_with_project_root())


def cmd_dashboard_setup() -> int:
    _start_dashboard_setup_8502()
    print("Streamlit arrancado (8502).")
    return 0


def main() -> int:
    _win_utf8_console()
    ap = argparse.ArgumentParser(description="ECGsim pipeline — arranque na raiz do repositório.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser(
        "full",
        help="Pipeline completo: pip, caso, ecgsim_aligned.mat (MATLAB se preciso), análise PA, sync, main.",
    )
    sub.add_parser(
        "matlab-export",
        help="Só MATLAB batch_export.m (exige caso: ECGSIM_CASE_DIR ou ecgsim_case_dir.txt).",
    )
    sub.add_parser(
        "analysis-pa-ecg",
        help="analysis_pa_ecg.py — garante .mat alinhado ao caso antes de correr.",
    )
    sub.add_parser(
        "main",
        help="Só src/main.py (garante .mat, purge data_raw/data_processed, pré-processamento, dashboard).",
    )
    sub.add_parser("dashboard-setup", help="Só Streamlit 8502 (configuração)")
    wp = sub.add_parser("workflow", help="Delega para src/ecgsim_workflow.py (ex.: sync, wait-case).")
    wp.add_argument("workflow_args", nargs=argparse.REMAINDER, help="Argumentos após workflow")

    args = ap.parse_args()
    if args.cmd == "full":
        return cmd_full()
    if args.cmd == "matlab-export":
        return cmd_matlab_export()
    if args.cmd == "analysis-pa-ecg":
        return cmd_analysis_pa_ecg()
    if args.cmd == "main":
        return cmd_main()
    if args.cmd == "dashboard-setup":
        return cmd_dashboard_setup()
    if args.cmd == "workflow":
        wa = list(args.workflow_args or [])
        if wa and wa[0] == "--":
            wa = wa[1:]
        return _run_workflow(wa)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
