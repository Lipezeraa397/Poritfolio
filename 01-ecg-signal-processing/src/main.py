import os
import sys

# Consola Windows: acentos nas mensagens [ECGsim] mesmo sem run.py
if sys.platform == "win32":
    for _stream in (sys.stdout, sys.stderr):
        if _stream is not None and hasattr(_stream, "reconfigure"):
            try:
                _stream.reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError, AttributeError):
                pass

from ecgsim_paths import repo_root_str
from ecgsim_run_log import run_log_path, start_run_log

PROJECT_ROOT = repo_root_str()
_run_log_path = start_run_log(PROJECT_ROOT, "main")
if _run_log_path:
    print(f"[ECGsim] Log desta execução: {_run_log_path}")

from refecg_io import sync_refecg_csvs_from_case
from srcpreprocess import (
    batch_preprocess,
    configure_backend,
    enforce_case_bound_raw_sources,
    ensure_aligned_mat_for_case,
    purge_non_case_files,
    refresh_data_raw_from_aligned_mat,
    require_ecgsim_case_dir,
    validate_data_raw_csv_batch,
)
from srcanalysis import batch_analysis

RAW_DIR = os.path.join(PROJECT_ROOT, "data_raw")
PROC_DIR = os.path.join(PROJECT_ROOT, "data_processed")

# Modo benchmark: env ECGSIM_BENCHMARK=1 — imprime tempos CPU vs GPU e evita gráficos interativos por defeito
BENCHMARK = os.environ.get("ECGSIM_BENCHMARK", "0").strip() == "1"
# Paralelismo no pré-processamento multi-ficheiro (GPU): ECGSIM_PARALLEL_PREPROCESS=1
PARALLEL_PREPROCESS = os.environ.get("ECGSIM_PARALLEL_PREPROCESS", "0").strip() == "1"
WARMUP = os.environ.get("ECGSIM_WARMUP", "1").strip() == "1"

try:
    case_path = require_ecgsim_case_dir()
except RuntimeError as exc:
    print(str(exc), file=sys.stderr)
    raise SystemExit(1) from exc

print(f"[ECGsim] Origem dos dados: caso real exportado pelo ECGsim em {case_path!r}")
print(
    "[ECGsim] Pipeline: passa-banda ~5–ECGSIM_LOWPASS_HZ Hz; detecção QRS (janela 0–150 ms, |ds/dt| máx.); "
    ".refECG → data_raw/refecg_*.csv antes do pré-processamento."
)

# Fonte única: dados de entrada precisam vir do caso informado pelo utilizador.
enforce_case_bound_raw_sources(PROJECT_ROOT, case_path)

ensure_aligned_mat_for_case(PROJECT_ROOT, case_path)
purge_non_case_files(PROJECT_ROOT, case_path)

if refresh_data_raw_from_aligned_mat(PROJECT_ROOT, case_path):
    pass
else:
    print(
        "[ECGsim] Aviso: não foi possível extrair leads de ecgsim_aligned.mat para data_raw/. "
        "Verifique scipy, o ficheiro .mat e analysis_export/ecgsim_aligned_case.txt."
    )

n_ref = sync_refecg_csvs_from_case(case_path, RAW_DIR)
if n_ref:
    print(f"[ECGsim] Convertidos {n_ref} ficheiro(s) .refECG do caso para CSV em data_raw/.")

purge_non_case_files(PROJECT_ROOT, case_path)

try:
    csv_inputs = validate_data_raw_csv_batch(RAW_DIR, min_recommended=3)
except RuntimeError as exc:
    print(str(exc), file=sys.stderr)
    raise SystemExit(1) from exc

print(f"[ECGsim] Ficheiros CSV em {RAW_DIR!r}: {len(csv_inputs)}")

configure_backend()

if BENCHMARK and WARMUP:
    try:
        import torch

        if torch.cuda.is_available():
            x = torch.randn(4096, device="cuda", dtype=torch.float64)
            y = torch.randn(4096, device="cuda", dtype=torch.float64)
            z = torch.mul(x, y).add_(torch.abs(x))
            torch.cuda.synchronize()
            del x, y, z
    except Exception:
        pass

if BENCHMARK:
    print("Modo benchmark ativo (ECGSIM_BENCHMARK=1).")

print("=== PRÉ-PROCESSAMENTO ===")
batch_preprocess(
    RAW_DIR,
    PROC_DIR,
    benchmark=BENCHMARK,
    parallel=PARALLEL_PREPROCESS,
)

print("\n=== ANÁLISE ===")
df_results = batch_analysis(
    PROC_DIR,
    benchmark=BENCHMARK,
    show_plot=not BENCHMARK,
)
if df_results is not None and not df_results.empty:
    print(f"[ECGsim] Análise concluída: {len(df_results)} registo(s) em CSV processados.")

print("\n=== DASHBOARD ===")
from dashboard import run_dashboard

run_dashboard(PROC_DIR)
if run_log_path():
    print(f"[ECGsim] Fim do main.py — log completo em: {run_log_path()}")
