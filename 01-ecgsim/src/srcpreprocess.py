# Pré-processamento com pipeline híbrido CPU/GPU.
# Opcional: CuPy (CUDA), PyTorch CUDA para vetores/normalização.
# Variáveis de ambiente (sem novos ficheiros):
#   ECGSIM_VECTOR_ENGINE = auto | torch | cupy | numpy
#   ECGSIM_PREPROCESS_WORKERS = número máximo de threads no batch paralelo
#   ECGSIM_MAX_PARALLEL_FILES = limite superior de paralelismo (cap)
#   ECGSIM_PREFER_ALIGNED_MAT_CSV — 0 para incluir todos os .csv em data_raw/ (default: 1,
#       prioriza ecgsim_aligned_lead_*.csv gerados a partir de ecgsim_aligned.mat).

import json
import os
import shutil
import subprocess
import sys
import threading
import time
from typing import List, Optional, Tuple
from concurrent.futures import ThreadPoolExecutor, as_completed

import numpy as np
import pandas as pd
from scipy.signal import butter, filtfilt

from ecgsim_paths import repo_root_str as _repo_root_str

# --- Estado global do backend (após configure_backend) ---
_BACKEND_INITIALIZED = False
GPU_AVAILABLE = False  # CuPy CUDA ativo para xp
TORCH_CUDA_AVAILABLE = False
TORCH = None  # módulo torch ou None
VECTOR_ENGINE = "numpy"  # "torch" | "cupy" | "numpy"
xp = np
# Resumo único para logs: CPU vs GPU (torch CUDA ou CuPy)
COMPUTE_DEVICE_LABEL = "CPU"

# Pool de tensores CUDA por comprimento (desativado em modo paralelo — evita corrida)
_TORCH_VEC_POOL = {}
_TORCH_POOL_LOCK = threading.Lock()


def configure_backend():
    """
    Deteta PyTorch CUDA, CuPy e fixa VECTOR_ENGINE (env ECGSIM_VECTOR_ENGINE, default auto).
    CuPy só é inicializado se o motor resolvido for cupy (um runtime GPU por pipeline).
    Idempotente.
    """
    global xp, GPU_AVAILABLE, TORCH_CUDA_AVAILABLE, TORCH, VECTOR_ENGINE, _BACKEND_INITIALIZED
    global COMPUTE_DEVICE_LABEL

    if _BACKEND_INITIALIZED:
        return bool(GPU_AVAILABLE or TORCH_CUDA_AVAILABLE)

    _BACKEND_INITIALIZED = True
    env_engine = os.environ.get("ECGSIM_VECTOR_ENGINE", "auto").strip().lower()

    TORCH = None
    TORCH_CUDA_AVAILABLE = False
    torch_err = None
    try:
        import torch as _torch

        TORCH = _torch
        TORCH_CUDA_AVAILABLE = bool(_torch.cuda.is_available())
    except Exception as e:
        TORCH = None
        TORCH_CUDA_AVAILABLE = False
        torch_err = repr(e)

    cupy_ok = False
    cupy_err = None
    try:
        import cupy as _cp

        cupy_ok = int(_cp.cuda.runtime.getDeviceCount()) >= 1
    except Exception as e:
        cupy_ok = False
        cupy_err = repr(e)

    desired = env_engine if env_engine in ("torch", "cupy", "numpy", "auto") else "auto"

    if desired == "auto":
        if TORCH_CUDA_AVAILABLE:
            VECTOR_ENGINE = "torch"
        elif cupy_ok:
            VECTOR_ENGINE = "cupy"
        else:
            VECTOR_ENGINE = "numpy"
    elif desired == "torch":
        VECTOR_ENGINE = "torch" if TORCH_CUDA_AVAILABLE else ("cupy" if cupy_ok else "numpy")
    elif desired == "cupy":
        VECTOR_ENGINE = "cupy" if cupy_ok else ("torch" if TORCH_CUDA_AVAILABLE else "numpy")
    else:
        VECTOR_ENGINE = "numpy"

    COMPUTE_DEVICE_LABEL = "CPU"

    if VECTOR_ENGINE == "cupy" and cupy_ok:
        import cupy as cp

        cp.cuda.Device(0).use()
        xp = cp
        GPU_AVAILABLE = True
        COMPUTE_DEVICE_LABEL = "GPU"
        try:
            dev_id = int(cp.cuda.Device().id)
        except Exception:
            dev_id = 0
        print(f"Backend vetorial: CuPy CUDA — device {dev_id}")
    else:
        xp = np
        GPU_AVAILABLE = False
        if desired == "cupy" and not cupy_ok:
            print(
                "Aviso: CuPy pedido mas indisponível — a usar CPU "
                "(NumPy ou PyTorch em CPU se aplicável)."
            )

    if VECTOR_ENGINE == "torch" and TORCH_CUDA_AVAILABLE and TORCH is not None:
        COMPUTE_DEVICE_LABEL = "GPU"
        try:
            name = TORCH.cuda.get_device_name(0)
        except Exception:
            name = "CUDA"
        print(f"Backend vetorial: PyTorch CUDA — {name}")
    elif VECTOR_ENGINE == "numpy":
        print("Backend vetorial: NumPy (CPU).")
        if torch_err:
            print(
                f"Aviso GPU: PyTorch não foi importado ({torch_err}). "
                "Instale PyTorch com suporte CUDA (wheel em pytorch.org) ou CuPy."
            )
        elif TORCH is not None and not TORCH_CUDA_AVAILABLE:
            try:
                build_cuda = str(TORCH.version.cuda)
            except Exception:
                build_cuda = "n/d"
            print(
                "Aviso GPU: PyTorch instalado mas torch.cuda.is_available() é False "
                f"(CUDA no build do wheel: {build_cuda}). "
                "Verifique o driver NVIDIA e instale o wheel cu118/cu121/etc. em pytorch.org."
            )
        elif not cupy_ok and cupy_err:
            print(
                f"Aviso GPU: CuPy não disponível ({cupy_err}). "
                "Ex.: pip install cupy-cuda12x (alinhe à versão CUDA do sistema)."
            )

    _print_pipeline_device_banner()

    return bool(GPU_AVAILABLE or TORCH_CUDA_AVAILABLE)


def _print_pipeline_device_banner() -> None:
    """Uma linha explícita CPU/GPU para conformidade com logs do pipeline."""
    detail = VECTOR_ENGINE
    if VECTOR_ENGINE == "torch" and TORCH_CUDA_AVAILABLE and TORCH is not None:
        try:
            detail = f"torch:{TORCH.cuda.get_device_name(0)}"
        except Exception:
            detail = "torch:CUDA"
    elif VECTOR_ENGINE == "cupy" and GPU_AVAILABLE:
        detail = "cupy:CUDA"
    print(f"[ECGsim] Dispositivo de cálculo: {COMPUTE_DEVICE_LABEL}  |  motor={detail}")


def normalize_series_time_seconds(t: np.ndarray) -> Tuple[np.ndarray, str]:
    """
    Garante que o eixo temporal está em segundos para filtros/derivadas coerentes.

    Heurística: séries com passo mediano ~1 unidade e t_max grande (>200) são
    tratadas como tempo em milissegundos e convertidas para segundos.
    Devolve (t_corrigido, mensagem) — mensagem vazia se não houver conversão.
    """
    t_np = np.asarray(t, dtype=np.float64).ravel()
    if t_np.size < 2:
        return t_np, ""
    dt = np.diff(t_np)
    med = float(np.median(dt))
    mx = float(np.max(t_np))
    mn = float(np.min(t_np))
    if med <= 0.0:
        raise ValueError(
            "Eixo temporal não monótono estritamente crescente (Δt ≤ 0). "
            "Verifique o CSV / export ECGsim."
        )
    if med < 1e-12:
        raise ValueError(
            f"Passo temporal mediano demasiado pequeno ({med} s). Possível erro de unidades."
        )
    # Milissegundos disfarçados de "segundos": 0,1,2,... com Δ≈1 e duração longa em ms
    if mx > 200.0 and 0.75 <= med <= 1.25 and mn >= 0.0:
        t_s = t_np * 1e-3
        return t_s, (
            "Eixo temporal convertido de milissegundos para segundos "
            f"(Δt_mediano≈{med:.4g} ms, t_max≈{mx:.4g})."
        )
    # Passos muito grandes num intervalo curto: provável escala errada
    if mx <= 3.0 and med > 0.05:
        raise ValueError(
            f"Escala temporal suspeita (Δt_mediano={med:.6g} s, duração≈{mx:.6g} s). "
            "Confirme que o tempo está em segundos e que a amostragem é plausível para ECG."
        )
    return t_np, ""


_SKIP_SHALLOW_ROOT = frozenset(
    {
        ".git",
        ".cursor",
        "__pycache__",
        "venv",
        ".venv",
        "node_modules",
        "analysis_export",
        "data_raw",
        "data_processed",
    }
)


def _is_ecgsim_export_dir(path: str) -> bool:
    """True se `path` tiver subpastas model e ecgs (layout de caso exportado pelo ECGsim)."""
    return os.path.isdir(os.path.join(path, "model")) and os.path.isdir(
        os.path.join(path, "ecgs")
    )


def try_resolve_ecgsim_case_dir(path: str) -> Optional[str]:
    """
    Pasta canónica do caso se `path` já tiver export mínimo ECGsim 3.0.1, ou se existir
    **exatamente um** subdiretório imediato com esse export (invólucro típico: pasta extra
    com um único `normal_male` / nome do caso por baixo).

    Devolve None se a pasta não existir, se não houver export mínimo nem um único filho
    válido, ou se houver **vários** filhos válidos (ambiguidade).
    """
    import srcventricle_tri as _vt

    if not (path or "").strip():
        return None
    ap = os.path.abspath(os.path.expanduser(path.strip()))
    if not os.path.isdir(ap):
        return None
    if _vt.case_dir_has_minimal_ecgsim3_export(ap):
        return ap
    candidates: List[str] = []
    try:
        for name in sorted(os.listdir(ap)):
            child = os.path.join(ap, name)
            if os.path.isdir(child) and _vt.case_dir_has_minimal_ecgsim3_export(child):
                candidates.append(os.path.abspath(child))
    except OSError:
        return None
    if len(candidates) == 1:
        return candidates[0]
    return None


def resolve_ecgsim_case_dir_or_raise(raw_dir: str) -> str:
    """
    Normaliza o caminho e garante export mínimo ECGsim 3.0.1 (ver `srcventricle_tri`).

    Aceita uma pasta **invólucro** com um único subdiretório exportado (ex.: `…\\Teste2`
    contendo só `normal_male` com `model`/`ecgs`). Nesse caso devolve o subcaminho e
    imprime um aviso `[ECGsim]`.

    Raises:
        RuntimeError: pasta inexistente, export incompleto, ou vários candidatos filhos.
    """
    import srcventricle_tri as _vt

    if not (raw_dir or "").strip():
        raise RuntimeError("Caminho do caso ECGsim vazio.")
    ap = os.path.abspath(os.path.expanduser(raw_dir.strip()))
    if not os.path.isdir(ap):
        raise RuntimeError(
            f"ECGSIM_CASE_DIR não é uma pasta válida: {ap!r}\n"
            "Corrija o caminho ou volte a exportar o caso no ECGsim."
        )
    if _vt.case_dir_has_minimal_ecgsim3_export(ap):
        return ap

    candidates: List[str] = []
    try:
        names = sorted(os.listdir(ap))
    except OSError as exc:
        raise RuntimeError(
            f"Não foi possível listar a pasta {ap!r}: {exc!r}"
        ) from exc
    for name in names:
        child = os.path.join(ap, name)
        if os.path.isdir(child) and _vt.case_dir_has_minimal_ecgsim3_export(child):
            candidates.append(os.path.abspath(child))

    if len(candidates) > 1:
        lines = "\n".join(f"  - {x}" for x in sorted(candidates))
        raise RuntimeError(
            "Vários exports ECGsim 3.0.1 válidos (export mínimo) encontrados como subpastas "
            f"imediatas de:\n  {ap!r}\n"
            "Defina ECGSIM_CASE_DIR (ou ecgsim_case_dir.txt) até à pasta do caso que contém "
            "diretamente `model` e `ecgs` (não a pasta invólucro partilhada).\n"
            f"Candidatos:\n{lines}"
        )

    if len(candidates) == 1:
        canon = candidates[0]
        print(
            "[ECGsim] Caminho apontava para uma pasta invólucro (sem model/ecgs na raiz); "
            "a usar o único export ECGsim 3.0.1 encontrado por baixo (layout típico após export):\n"
            f"  {canon!r}"
        )
        return canon

    if _is_ecgsim_export_dir(ap):
        raise RuntimeError(_vt.explain_minimal_ecgsim3_missing(ap))
    raise RuntimeError(
        f"A pasta {ap!r} não contém um export mínimo ECGsim 3.0.1 (model/, ecgs/, "
        "ventricular_beats/beat1/user.source, ecgs/*.refECG) nem uma **única** subpasta com esse layout.\n"
        "O ECGsim exporta normalmente uma pasta com `model` e `ecgs` no mesmo nível; "
        "se exportou para `…\\MeuEstudo\\normal_male`, defina o caminho até `…\\normal_male` "
        "ou use a pasta pai apenas se tiver um único caso exportado dentro."
    )


def _case_scan_max_depth() -> int:
    """Profundidade máxima (pastas abaixo da raiz do projeto) para procurar exports. Env: ECGSIM_CASE_SCAN_DEPTH."""
    raw = os.environ.get("ECGSIM_CASE_SCAN_DEPTH", "6").strip()
    try:
        d = int(raw)
    except ValueError:
        d = 6
    return max(1, min(d, 12))


def discover_case_exports_in_project(project_root: Optional[str] = None) -> List[str]:
    """
    Localiza pastas de caso exportadas pelo ECGsim (cada uma com `model` e `ecgs`).

    Percorre até N níveis a partir da raiz do repositório (por defeito 6; env ECGSIM_CASE_SCAN_DEPTH),
    excluindo pastas de dados/build no primeiro nível. Cobre `ECGsim\\cases\\...` e árvores profundas.
    """
    root = os.path.abspath(project_root or _repo_root_str())
    found: set[str] = set()
    max_depth = _case_scan_max_depth()

    def walk(rel_depth: int, base: str) -> None:
        if rel_depth > max_depth:
            return
        try:
            ab = os.path.abspath(base)
        except OSError:
            return
        if _is_ecgsim_export_dir(ab):
            found.add(ab)
        if rel_depth >= max_depth:
            return
        try:
            names = sorted(os.listdir(ab))
        except OSError:
            return
        for name in names:
            child = os.path.join(ab, name)
            if not os.path.isdir(child):
                continue
            if rel_depth == 0 and name in _SKIP_SHALLOW_ROOT:
                continue
            walk(rel_depth + 1, child)

    walk(0, root)
    return sorted(found)


def pick_export_case_dir_among_candidates(
    project_root: str, candidates: List[str]
) -> str:
    """
    Escolhe um export quando há vários candidatos (todos com `model` e `ecgs`).

    Critério: **mais profundo** em relação à raiz do repositório (mais segmentos no
    `relpath`); empates por comprimento total do caminho e ordem lexicográfica.
    Assim, `Meu caso\\normal_male` prevalece sobre `normal_male` na raiz do projeto.
    """
    if not candidates:
        raise ValueError("lista de candidatos vazia")
    if len(candidates) == 1:
        return os.path.abspath(candidates[0])
    root = os.path.abspath(project_root)

    def sort_key(p: str) -> Tuple[int, int, str]:
        ap = os.path.abspath(p)
        try:
            rel = os.path.relpath(ap, root)
        except ValueError:
            return (0, 0, ap)
        depth = len(rel.split(os.sep)) if rel not in (".", os.curdir) else 0
        return (-depth, -len(ap), ap)

    ordered = sorted(candidates, key=sort_key)
    return str(ordered[0])


def filter_matlab_ready_case_dirs(case_dirs: List[str]) -> List[str]:
    """
    Pastas de caso com export mínimo ECGsim 3.x (model/, ecgs/, user.source, .refECG).
    Entre candidatos, preferem-se pastas com ventricle.tri MBF válido (ver srcventricle_tri).
    """
    import srcventricle_tri as _vt

    out: List[str] = []
    for p in case_dirs:
        ap = os.path.abspath(p)
        if _vt.case_dir_has_minimal_ecgsim3_export(ap):
            out.append(ap)

    def sort_key(p: str) -> Tuple[bool, str]:
        ap = os.path.abspath(p)
        tri_ok = _vt.case_dir_has_valid_canonical_ventricle_tri(ap)
        return (not tri_ok, ap)

    return sorted(out, key=sort_key)


def validate_ecgsim_case_matlab_readiness(case_dir: str) -> None:
    """Falha se faltar export mínimo ECGsim 3.x ou se ventricle.tri existir mas for MBF inválido."""
    import srcventricle_tri as _vt

    project_root = _repo_root_str()
    _vt.validate_case_for_pipeline_or_raise(case_dir, project_root)


def discover_bundled_case_exports(project_root: Optional[str] = None) -> List[str]:
    """Alias histórico — igual a discover_case_exports_in_project."""
    return discover_case_exports_in_project(project_root)


def try_resolve_case_dir_from_bundled_cases(
    project_root: Optional[str] = None,
) -> Optional[str]:
    """
    Se existir pelo menos um export **pronto para pipeline** no projeto (model\\ecgs\\, user.source,
    .refECG; ventricle.tri opcional),
    devolve o caminho escolhido (o mais profundo na árvore, entre os prontos para MATLAB).

    Se existirem pastas com model\\ e ecgs\\ mas **nenhuma** tiver o export mínimo ECGsim 3.x,
    devolve None e imprime em stderr a lista de pastas incompletas.
    """
    root = os.path.abspath(project_root or _repo_root_str())
    c = discover_case_exports_in_project(root)
    ready = filter_matlab_ready_case_dirs(c)
    if ready:
        return pick_export_case_dir_among_candidates(root, ready)
    if c:
        lines = "\n".join(f"  - {p}" for p in sorted(c))
        print(
            "[ECGsim] ERRO: há pastas com model\\ e ecgs\\, mas nenhuma tem o export mínimo "
            "ECGsim 3.x (ecgs\\*.refECG + ventricular_beats\\beat1\\user.source).\n"
            f"Pastas sem critério mínimo:\n{lines}\n"
            "Exporte o caso no ECGsim (File → Export) ou defina ECGSIM_CASE_DIR / ecgsim_case_dir.txt.\n"
            "Opcional: model\\ventricle.tri para malha/endocard — ver srcventricle_tri.py.",
            file=sys.stderr,
        )
        return None
    return None


def _read_ecgsim_case_dir_from_txt(root_hint: str) -> str:
    """Primeira linha útil de ecgsim_case_dir.txt (comentários # ignorados)."""
    path = os.path.join(root_hint, "ecgsim_case_dir.txt")
    if not os.path.isfile(path):
        return ""
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                s = line.strip()
                if s and not s.startswith("#"):
                    return os.path.abspath(os.path.expanduser(s))
    except OSError:
        return ""
    return ""


def _norm_case_path(path: str) -> str:
    return os.path.normcase(os.path.abspath(os.path.realpath(path)))


def _remove_aligned_lead_csvs(raw_dir: str) -> None:
    """Remove exportações ecgsim_aligned_lead_*.csv (evita usar leads de um .mat antigo)."""
    if not os.path.isdir(raw_dir):
        return
    for fn in os.listdir(raw_dir):
        if fn.startswith("ecgsim_aligned_lead_") and fn.lower().endswith(".csv"):
            try:
                os.remove(os.path.join(raw_dir, fn))
            except OSError:
                pass


def _remove_refecg_csvs(raw_dir: str) -> None:
    """Remove exportações refecg_*.csv (evita mistura entre casos diferentes)."""
    if not os.path.isdir(raw_dir):
        return
    for fn in os.listdir(raw_dir):
        if fn.startswith("refecg_") and fn.lower().endswith(".csv"):
            try:
                os.remove(os.path.join(raw_dir, fn))
            except OSError:
                pass


def enforce_case_bound_raw_sources(project_root: str, case_dir: str) -> None:
    """
    Garante que data_raw/ reflita apenas o caso ECGsim informado pelo utilizador.

    Se o caso mudou desde a última execução, remove CSVs derivados do caso anterior
    (ecgsim_aligned_lead_*.csv e refecg_*.csv) antes da nova sincronização.
    """
    raw_dir = os.path.join(project_root, "data_raw")
    marker_dir = os.path.join(project_root, "analysis_export")
    marker_path = os.path.join(marker_dir, "data_raw_case_marker.txt")
    os.makedirs(marker_dir, exist_ok=True)
    prev = ""
    if os.path.isfile(marker_path):
        try:
            with open(marker_path, encoding="utf-8") as fh:
                prev = (fh.read() or "").strip()
        except OSError:
            prev = ""
    changed = bool(prev) and _norm_case_path(prev) != _norm_case_path(case_dir)
    if changed:
        _remove_aligned_lead_csvs(raw_dir)
        _remove_refecg_csvs(raw_dir)
        print(
            "[ECGsim] Caso ECGsim alterado: limpei CSVs derivados do caso anterior em data_raw/."
        )
    try:
        with open(marker_path, "w", encoding="utf-8") as fh:
            fh.write(os.path.abspath(case_dir).strip())
    except OSError:
        pass


def refresh_data_raw_from_aligned_mat(project_root: str, case_dir: str) -> bool:
    """
    Extrai cada coluna de ECG de analysis_export/ecgsim_aligned.mat para data_raw/
    (ecgsim_aligned_lead_XX.csv), alinhado ao export usado no MATLAB.

    Evita dados de exemplo em data_raw/ quando o .mat foi gerado a partir do caso atual.
    Não sobrescreve se o .mat parecer mais antigo que model/ventricle.tri (se existir) ou
    ventricular_beats/beat1/user.source ou se
    ecgsim_run_params.json indicar outro caso (após sync); nesses casos remove leads
    antigos ecgsim_aligned_lead_*.csv para não misturar com o caso atual.
    """
    mat_path = os.path.join(project_root, "analysis_export", "ecgsim_aligned.mat")
    raw_dir = os.path.join(project_root, "data_raw")
    min_bytes = 1024
    if not os.path.isfile(mat_path) or os.path.getsize(mat_path) < min_bytes:
        return False

    marker_path = os.path.join(project_root, "analysis_export", "ecgsim_aligned_case.txt")
    if os.path.isfile(marker_path):
        try:
            with open(marker_path, encoding="utf-8") as mf:
                marked = mf.read().strip()
            if marked and _norm_case_path(marked) != _norm_case_path(case_dir):
                print(
                    "[ECGsim] Aviso: ecgsim_aligned.mat foi gerado para outra pasta (ver analysis_export/ecgsim_aligned_case.txt). "
                    "Execute o MATLAB (batch_export.m) para este caso antes do main.py."
                )
                _remove_aligned_lead_csvs(raw_dir)
                return False
        except OSError:
            pass

    tri = os.path.join(case_dir, "model", "ventricle.tri")
    user_src = os.path.join(case_dir, "ventricular_beats", "beat1", "user.source")
    try:
        ref_mt = None
        if os.path.isfile(tri):
            ref_mt = os.path.getmtime(tri)
        elif os.path.isfile(user_src):
            ref_mt = os.path.getmtime(user_src)
        if ref_mt is not None and ref_mt > os.path.getmtime(mat_path) + 0.5:
            print(
                "[ECGsim] Aviso: dados do caso (ventricle.tri ou user.source) são mais recentes que "
                "analysis_export/ecgsim_aligned.mat. Execute o MATLAB (matlab/batch_export.m) antes do main.py."
            )
            _remove_aligned_lead_csvs(raw_dir)
            return False
    except OSError:
        pass

    params_path = os.path.join(project_root, "analysis_export", "ecgsim_run_params.json")
    if os.path.isfile(params_path):
        try:
            with open(params_path, encoding="utf-8") as fh:
                js = json.load(fh)
            resolved = (js.get("case_dir_resolved") or "").strip()
            if resolved and _norm_case_path(resolved) != _norm_case_path(case_dir):
                print(
                    "[ECGsim] Aviso: analysis_export/ecgsim_run_params.json refere outro caso que o atual; "
                    "não atualizo data_raw/ a partir do .mat (dados desalinhados). "
                    "Execute: python run.py workflow sync (após o export MATLAB) ou python run.py full."
                )
                _remove_aligned_lead_csvs(raw_dir)
                return False
        except (OSError, json.JSONDecodeError, TypeError):
            pass

    try:
        from scipy.io import loadmat
    except ImportError:
        print("[ECGsim] scipy necessário para extrair ECG do .mat para data_raw/.")
        return False

    raw_mat = loadmat(mat_path, squeeze_me=True, struct_as_record=False)
    time = np.asarray(raw_mat["time"], dtype=np.float64).ravel()
    time, _t_note = normalize_series_time_seconds(time)
    ecg = np.asarray(raw_mat["ECG"], dtype=np.float64)
    nt = int(time.size)
    if ecg.ndim != 2:
        print("[ECGsim] ECG no .mat não é matriz 2D.")
        return False
    if ecg.shape[0] != nt and ecg.shape[1] == nt:
        ecg = ecg.T
    if ecg.shape[0] != nt:
        print(
            f"[ECGsim] Incompatível: len(time)={nt}, forma ECG {ecg.shape}. "
            "Não foi possível exportar leads para data_raw/."
        )
        return False
    n_leads = int(ecg.shape[1])

    os.makedirs(raw_dir, exist_ok=True)
    _remove_aligned_lead_csvs(raw_dir)

    for j in range(n_leads):
        s = np.asarray(ecg[:, j], dtype=np.float64)
        out_fn = f"ecgsim_aligned_lead_{j + 1:02d}.csv"
        out_path = os.path.join(raw_dir, out_fn)
        pd.DataFrame({"tempo": time, "sinal": s}).to_csv(out_path, index=False)

    print(
        f"[ECGsim] data_raw/ atualizado com {n_leads} série(s) extraída(s) de ecgsim_aligned.mat "
        f"(mesmo export que readECGsim / export_ecgsim_aligned)."
    )
    return True


def require_ecgsim_case_dir() -> str:
    """
    Exige ECGSIM_CASE_DIR apontando para um export real do ECGsim.
    Interrompe o processo com mensagem instrutiva se inválido.
    """
    root_hint = _repo_root_str()
    raw = os.environ.get("ECGSIM_CASE_DIR", "").strip()
    if not raw:
        from_txt = _read_ecgsim_case_dir_from_txt(root_hint)
        if from_txt:
            raw = from_txt
            os.environ["ECGSIM_CASE_DIR"] = raw
            print(f"[ECGsim] ECGSIM_CASE_DIR a partir de ecgsim_case_dir.txt:\n  {raw}")
    if not raw:
        candidates = discover_case_exports_in_project(root_hint)
        ready = filter_matlab_ready_case_dirs(candidates)
        if len(ready) >= 1:
            raw = pick_export_case_dir_among_candidates(root_hint, ready)
            if len(ready) == 1:
                print(
                    "[ECGsim] ECGSIM_CASE_DIR não definida — a usar o único export **pronto para pipeline** "
                    f"(ECGsim 3.x mínimo) no projeto:\n  {raw}"
                )
            else:
                print(
                    "[ECGsim] Aviso: vários exports completos no projeto; a usar o mais profundo "
                    "na árvore. Candidatos com export mínimo ECGsim 3.x:"
                )
                for p in sorted(ready):
                    print(f"  - {p}")
                if len(candidates) > len(ready):
                    print(
                        "[ECGsim] Nota: outras pastas com model/ecgs foram ignoradas por "
                        "falta de export mínimo ECGsim 3.x (user.source / .refECG)."
                    )
                print(f"  -> ECGSIM_CASE_DIR: {raw}")
            os.environ["ECGSIM_CASE_DIR"] = raw
        elif len(candidates) >= 1:
            lines = "\n".join(f"  - {p}" for p in sorted(candidates))
            raise RuntimeError(
                "Foram encontradas pastas com model\\ e ecgs\\, mas **nenhuma** tem o export mínimo "
                "ECGsim 3.x (ecgs\\*.refECG e ventricular_beats\\beat1\\user.source).\n"
                f"Pastas incompletas:\n{lines}\n"
                "Use File → Export no ECGsim ou defina ECGSIM_CASE_DIR para uma pasta válida.\n"
                "Opcional: model\\ventricle.tri para malha 3D — ver srcventricle_tri.py."
            )
    if not raw:
        app_like = os.path.join(root_hint, "ECGsim")
        extra = ""
        if os.path.isdir(app_like) and not (
            os.path.isdir(os.path.join(app_like, "model"))
            and os.path.isdir(os.path.join(app_like, "ecgs"))
        ):
            extra = (
                f"\n\nA pasta {app_like!r} contém a aplicação ECGsim (ex.: ECGsim.exe), "
                "não um caso exportado. ECGSIM_CASE_DIR deve apontar para a pasta criada "
                "pelo export do caso (com subpastas 'model' e 'ecgs').\n"
                "Se o caso está em pastas como Meu caso\\normal_male, ECGSIM_CASE_DIR deve ser "
                "a pasta **pai** de `ecgs` (a mesma que contém `model` e `ecgs`), não só …\\ecgs.\n"
                "Com exports válidos na árvore (até 3 níveis), a resolução escolhe o mais profundo; "
                "se não for o caso pretendido, defina ECGSIM_CASE_DIR ou ecgsim_case_dir.txt."
            )
        raise RuntimeError(
            "ECGSIM_CASE_DIR não está definida.\n"
            "Esta pipeline exige dados reais exportados pelo ECGsim.\n"
            "  PowerShell:\n"
            '    $env:ECGSIM_CASE_DIR = "pasta_exportada_pelo_ECGsim"\n'
            "  CMD:\n"
            '    set "ECGSIM_CASE_DIR=pasta_exportada_pelo_ECGsim"\n'
            "  Ou crie ecgsim_case_dir.txt na raiz do projeto com esse caminho na primeira linha.\n"
            "A pasta do caso deve conter as subpastas 'model' e 'ecgs' (layout do export oficial)."
            + extra
        )
    path = os.path.abspath(os.path.expanduser(raw))
    path = resolve_ecgsim_case_dir_or_raise(path)
    os.environ["ECGSIM_CASE_DIR"] = path
    validate_ecgsim_case_matlab_readiness(path)
    return path


def _prefer_aligned_mat_csv_names() -> bool:
    return os.environ.get("ECGSIM_PREFER_ALIGNED_MAT_CSV", "1").strip() != "0"


def list_raw_csv_files(input_dir: str) -> List[str]:
    """
    Lista ordenada de ficheiros .csv em data_raw (apenas nomes).

    Se existir pelo menos um ecgsim_aligned_lead_*.csv (export a partir do .mat alinhado)
    e ECGSIM_PREFER_ALIGNED_MAT_CSV não for 0, devolve só esses ficheiros — evita misturar
    com CSV de exemplo (ex.: exemplo.csv) ou com refecg_*.csv gerados a partir de .refECG.
    Com ECGSIM_PREFER_ALIGNED_MAT_CSV=0, entram todos os .csv da pasta (incl. refecg_*).
    """
    if not os.path.isdir(input_dir):
        return []
    all_csv = sorted(f for f in os.listdir(input_dir) if f.lower().endswith(".csv"))
    strict_case_source = os.environ.get("ECGSIM_STRICT_CASE_SOURCE", "1").strip() != "0"
    if strict_case_source:
        all_csv = [
            f
            for f in all_csv
            if f.startswith("ecgsim_aligned_lead_") or f.startswith("refecg_")
        ]
    if _prefer_aligned_mat_csv_names():
        aligned = [
            f
            for f in all_csv
            if f.startswith("ecgsim_aligned_lead_") and f.lower().endswith(".csv")
        ]
        if aligned:
            return aligned
    return list(all_csv)


def _clean_processed_outputs_for_selected_inputs(output_dir: str, raw_files: List[str]) -> None:
    """
    Remove CSVs processados que não pertencem ao lote atual selecionado.

    Evita que `data_processed/` mantenha ficheiros de runs antigos/caso anterior.
    """
    if not os.path.isdir(output_dir):
        return
    expected = {fn.replace(".csv", "_proc.csv") for fn in raw_files}
    for fn in os.listdir(output_dir):
        if not fn.lower().endswith(".csv"):
            continue
        if fn not in expected:
            try:
                os.remove(os.path.join(output_dir, fn))
            except OSError:
                pass


def _is_allowed_case_raw_csv(filename: str) -> bool:
    """CSV permitido em data_raw/: leads do .mat alinhado ou conversão .refECG do caso."""
    fl = filename.lower()
    if not fl.endswith(".csv"):
        return False
    return fl.startswith("ecgsim_aligned_lead_") or fl.startswith("refecg_")


def purge_non_case_files(project_root: str, case_dir: str) -> None:
    """
    Remove CSVs em ``data_raw/`` e ``data_processed/`` que não pertencem ao caso atual.

    Em ``data_raw/``: mantém apenas ``ecgsim_aligned_lead_*.csv`` e ``refecg_*.csv``.

    Em ``data_processed/``: mantém ``*_proc.csv`` só se existir o CSV fonte correspondente
    em ``data_raw/`` (ex.: ``foo.csv`` -> ``foo_proc.csv``).

    ``case_dir`` aparece nas mensagens de log para contexto.
    """
    case_tag = os.path.basename(_norm_abs(case_dir).rstrip(os.sep))
    raw_dir = os.path.join(project_root, "data_raw")
    proc_dir = os.path.join(project_root, "data_processed")
    removed_raw: List[str] = []
    removed_proc: List[str] = []

    if os.path.isdir(raw_dir):
        for fn in os.listdir(raw_dir):
            if not fn.lower().endswith(".csv"):
                continue
            if _is_allowed_case_raw_csv(fn):
                continue
            path = os.path.join(raw_dir, fn)
            try:
                os.remove(path)
                removed_raw.append(fn)
            except OSError:
                pass

    raw_basenames: set[str] = set()
    if os.path.isdir(raw_dir):
        for fn in os.listdir(raw_dir):
            if fn.lower().endswith(".csv"):
                raw_basenames.add(fn)

    if os.path.isdir(proc_dir):
        for fn in os.listdir(proc_dir):
            fl = fn.lower()
            if not fl.endswith(".csv"):
                continue
            if not fl.endswith("_proc.csv"):
                continue
            base_csv = fn[: -len("_proc.csv")] + ".csv"
            if base_csv in raw_basenames:
                continue
            path = os.path.join(proc_dir, fn)
            try:
                os.remove(path)
                removed_proc.append(fn)
            except OSError:
                pass

    if removed_raw:
        preview = removed_raw[:12]
        extra = f" (+{len(removed_raw) - 12} mais)" if len(removed_raw) > 12 else ""
        print(
            f"[ECGsim] data_raw/: removidos {len(removed_raw)} ficheiro(s) não pertencentes ao caso atual "
            f"(mantém ecgsim_aligned_lead_*.csv e refecg_*.csv) [{case_tag}]: {preview}{extra}"
        )
    if removed_proc:
        preview = removed_proc[:12]
        extra = f" (+{len(removed_proc) - 12} mais)" if len(removed_proc) > 12 else ""
        print(
            f"[ECGsim] data_processed/: removidos {len(removed_proc)} ficheiro(s) sem CSV fonte ativo em data_raw/ "
            f"[{case_tag}]: {preview}{extra}"
        )


def _read_ecgsim_aligned_marker(marker_path: str) -> str:
    if not os.path.isfile(marker_path):
        return ""
    try:
        with open(marker_path, encoding="utf-8") as fh:
            return (fh.read() or "").strip()
    except OSError:
        return ""


def _aligned_mat_invalid_reason(mat_path: str, case_dir: str, marker_path: str) -> Optional[str]:
    """
    Devolve mensagem curta se ``ecgsim_aligned.mat`` não for válido para ``case_dir``;
    caso contrário None.
    """
    min_bytes = 1024
    if not os.path.isfile(mat_path) or os.path.getsize(mat_path) < min_bytes:
        return "ausente ou demasiado pequeno"
    marked = _read_ecgsim_aligned_marker(marker_path)
    if not marked:
        return "marcador ecgsim_aligned_case.txt em falta"
    if _norm_case_path(marked) != _norm_case_path(case_dir):
        return "marcador não coincide com o caso atual"
    tri = os.path.join(case_dir, "model", "ventricle.tri")
    user_src = os.path.join(case_dir, "ventricular_beats", "beat1", "user.source")
    try:
        ref_mt = None
        if os.path.isfile(tri):
            ref_mt = os.path.getmtime(tri)
        elif os.path.isfile(user_src):
            ref_mt = os.path.getmtime(user_src)
        if ref_mt is not None and ref_mt > os.path.getmtime(mat_path) + 0.5:
            return "caso (ventricle.tri/user.source) mais recente que o .mat"
    except OSError:
        pass
    return None


def ensure_aligned_mat_for_case(project_root: str, case_dir: str) -> bool:
    """
    Garante ``analysis_export/ecgsim_aligned.mat`` válido para o caso atual (marcador + mtime).

    Se necessário, invoca ``matlab -batch`` com ``matlab/batch_export.m`` (mesmo fluxo que ``run.py``).
    Levanta ``RuntimeError`` se o MATLAB não estiver disponível e o .mat for inválido.
    """
    mat_path = os.path.join(project_root, "analysis_export", "ecgsim_aligned.mat")
    marker_path = os.path.join(project_root, "analysis_export", "ecgsim_aligned_case.txt")
    reason = _aligned_mat_invalid_reason(mat_path, case_dir, marker_path)
    if reason is None:
        return True

    matlab = shutil.which("matlab")
    if not matlab:
        raise RuntimeError(
            f"[ECGsim] ecgsim_aligned.mat inválido ({reason}) e o executável 'matlab' não está no PATH. "
            "Instale o MATLAB ou adicione-o ao PATH, ou execute `python run.py full` / "
            "`python run.py matlab-export` antes do main.py."
        )

    print(
        f"[ECGsim] ecgsim_aligned.mat ausente/desatualizado para o caso atual ({reason}); "
        "a invocar MATLAB (matlab/batch_export.m)..."
    )
    env = {k: str(v) for k, v in os.environ.items()}
    env["ECGSIM_PROJECT_ROOT"] = os.path.abspath(project_root)
    env["ECGSIM_CASE_DIR"] = os.path.abspath(case_dir)
    batch = (
        "try, run(fullfile(getenv('ECGSIM_PROJECT_ROOT'),'matlab','batch_export.m'));"
        "catch ME, disp(getReport(ME,'extended')); exit(1); end; exit(0);"
    )
    r = subprocess.run(
        [matlab, "-batch", batch],
        cwd=os.path.abspath(project_root),
        env=env,
    )
    if r.returncode != 0:
        raise RuntimeError(
            f"[ECGsim] MATLAB terminou com erro (código {r.returncode}) ao executar batch_export.m. "
            "Verifique ECGSIM_CASE_DIR e o export ECGsim."
        )
    if not os.path.isfile(mat_path) or os.path.getsize(mat_path) < 1024:
        raise RuntimeError("[ECGsim] batch_export.m não produziu ecgsim_aligned.mat válido.")
    still = _aligned_mat_invalid_reason(mat_path, case_dir, marker_path)
    if still is not None:
        raise RuntimeError(
            f"[ECGsim] Após MATLAB, ecgsim_aligned.mat continua inválido: {still}"
        )
    return True


def validate_data_raw_csv_batch(input_dir: str, *, min_recommended: int = 3) -> List[str]:
    """
    Garante existência de CSV reais para pré-processamento.
    Avisa se houver menos do que `min_recommended` ficheiros.
    """
    files = list_raw_csv_files(input_dir)
    if not files:
        raise RuntimeError(
            f"Nenhum ficheiro .csv encontrado em {input_dir!r}.\n"
            "Opções: (1) MATLAB export_ecg_lead_csv ou batch_export.m (ecgsim_aligned_lead_*.csv); "
            "(2) main.py converte ecgs/*.refECG → refecg_*.csv (ou `python run.py workflow refecg-sync`); "
            "(3) se existirem refecg_*.csv mas o pipeline ignora-os, defina ECGSIM_PREFER_ALIGNED_MAT_CSV=0 "
            "ou remova ecgsim_aligned_lead_*.csv quando quiser usar só o export .refECG."
        )
    if len(files) < int(min_recommended):
        print(
            f"[ECGsim] Aviso: apenas {len(files)} ficheiro(s) .csv em {input_dir!r}; "
            f"recomendam-se pelo menos {min_recommended} para análise em lote robusta."
        )
    return files


def to_xp(a, dtype=None):
    """CuPy H2D quando motor cupy ativo; caso contrário NumPy."""
    if dtype is None:
        dtype = xp.float64 if xp is not np else np.float64
    arr = np.asarray(a, dtype=np.float64)
    if VECTOR_ENGINE == "cupy" and GPU_AVAILABLE:
        return xp.asarray(arr, dtype=dtype)
    return np.asarray(arr, dtype=dtype)


def to_numpy(a):
    """D2H para CSV/matplotlib."""
    if VECTOR_ENGINE == "cupy" and GPU_AVAILABLE and xp is not np:
        return xp.asnumpy(a)
    return np.asarray(a)


def _get_torch_device():
    if TORCH is not None and TORCH_CUDA_AVAILABLE:
        return TORCH.device("cuda", 0)
    return TORCH.device("cpu") if TORCH is not None else None


def _get_torch_vector_buffer(n: int, device, parallel: bool):
    """Reutiliza buffer 1D float64 no device; em paralelo usa TLS para evitar corrida."""
    if parallel:
        tls = threading.current_thread()
        if not hasattr(tls, "_ecgsim_torch_buf"):
            tls._ecgsim_torch_buf = {}
        pool = tls._ecgsim_torch_buf
    else:
        pool = _TORCH_VEC_POOL

    def _make():
        return TORCH.empty(n, device=device, dtype=TORCH.float64)

    if parallel:
        key = n
        if key not in pool:
            pool[key] = _make()
        return pool[key]

    with _TORCH_POOL_LOCK:
        if n not in pool:
            pool[n] = _make()
        return pool[n]


def _normalize_numpy_cpu(s_filt: np.ndarray) -> np.ndarray:
    s_filt = np.asarray(s_filt, dtype=np.float64)
    peak = np.max(np.abs(s_filt))
    if peak <= 1e-6:
        return np.zeros_like(s_filt)
    return s_filt / peak


def _normalize_vector_gpu(
    s_filt: np.ndarray,
    *,
    benchmark: bool,
    parallel: bool,
):
    """
    Normalização por |.|max em float64 no motor escolhido (torch/cupy/numpy).
    """
    s_filt = np.asarray(s_filt, dtype=np.float64)
    n = s_filt.size

    if VECTOR_ENGINE == "torch" and TORCH_CUDA_AVAILABLE and TORCH is not None:
        device = _get_torch_device()
        buf = _get_torch_vector_buffer(n, device, parallel)
        # cópia única H2D no buffer reutilizável
        buf[:n].copy_(TORCH.from_numpy(s_filt).to(device, non_blocking=True))
        v = buf[:n]

        if benchmark:
            t0 = time.perf_counter()
            _ = _normalize_numpy_cpu(s_filt)
            t_cpu = (time.perf_counter() - t0) * 1000.0

            t1 = time.perf_counter()
            peak = TORCH.max(TORCH.abs(v))
            s_out = v / peak if float(peak.item()) != 0.0 else v.clone()
            TORCH.cuda.synchronize()
            t_gpu = (time.perf_counter() - t1) * 1000.0
            sp = (t_cpu / t_gpu) if t_gpu > 1e-9 else float("inf")
            print(
                f"  [bench] normalização: CPU {t_cpu:.3f} ms | GPU(torch) {t_gpu:.3f} ms | speedup {sp:.2f}x"
            )
            return s_out.detach().cpu().numpy()

        peak = TORCH.max(TORCH.abs(v))
        pk = float(peak.item())
        if pk <= 1e-6:
            return np.zeros_like(s_filt)
        s_out = v / peak
        TORCH.cuda.synchronize()
        return s_out.detach().cpu().numpy()

    if VECTOR_ENGINE == "cupy" and GPU_AVAILABLE:
        s_gpu = to_xp(s_filt)
        if benchmark:
            t0 = time.perf_counter()
            _ = _normalize_numpy_cpu(s_filt)
            t_cpu = (time.perf_counter() - t0) * 1000.0

            t1 = time.perf_counter()
            peak = xp.max(xp.abs(s_gpu))
            pk = float(np.asarray(to_numpy(peak)).reshape(-1)[0])
            if pk == 0.0:
                s_norm = s_gpu
            else:
                s_norm = s_gpu / peak
            try:
                xp.cuda.Device().synchronize()
            except Exception:
                pass
            t_gpu = (time.perf_counter() - t1) * 1000.0
            sp = (t_cpu / t_gpu) if t_gpu > 1e-9 else float("inf")
            print(
                f"  [bench] normalização: CPU {t_cpu:.3f} ms | GPU(cupy) {t_gpu:.3f} ms | speedup {sp:.2f}x"
            )
            return to_numpy(s_norm)

        peak = xp.max(xp.abs(s_gpu))
        pk = float(np.asarray(to_numpy(peak)).reshape(-1)[0])
        if pk <= 1e-6:
            s_norm = xp.zeros_like(s_gpu)
        else:
            s_norm = s_gpu / peak
        return to_numpy(s_norm)

    return _normalize_numpy_cpu(s_filt)


def apply_lowpass_butterworth_cpu(t, s, fc_hz, order=4):
    """
    CPU — SciPy: projeto e aplicação do filtro passa-baixa (filtfilt).
    Mantém precisão em float64 antes de qualquer etapa GPU.
    """
    t = np.asarray(t, dtype=np.float64)
    s = np.asarray(s, dtype=np.float64)
    dt = np.mean(np.diff(t))
    fs = 1.0 / dt
    nyq = fs / 2.0
    if fc_hz <= 0 or fc_hz >= nyq:
        raise ValueError("Frequência de corte inválida em relação a Nyquist.")
    b, a = butter(order, fc_hz / nyq, btype="low")
    s_filt = filtfilt(b, a, s)
    return s_filt


# Passa-banda ECG (QRS): passa-alto fixo; limite superior reutiliza ECGSIM_LOWPASS_HZ (nome histórico).
ECGSIM_BANDPASS_LOW_HZ = 5.0


def apply_bandpass_butterworth_cpu(
    t,
    s,
    high_hz: float,
    *,
    low_hz: float = ECGSIM_BANDPASS_LOW_HZ,
    order: int = 4,
) -> np.ndarray:
    """
    CPU — SciPy Butterworth passa-banda (filtfilt), 4ª ordem.
    ``high_hz`` é a frequência superior da banda (Hz); ``low_hz`` o inferior (default 5 Hz).
    """
    t = np.asarray(t, dtype=np.float64)
    s = np.asarray(s, dtype=np.float64)
    if t.size < 8:
        raise ValueError("Série demasiado curta para filtro passa-banda estável.")
    dt = np.mean(np.diff(t))
    if dt <= 0:
        raise ValueError("Passo temporal inválido (dt <= 0).")
    fs = 1.0 / dt
    nyq = fs / 2.0
    lo = float(low_hz)
    hi = float(high_hz)
    if not (0 < lo < hi < nyq):
        raise ValueError(
            f"Banda passa-banda inválida: precisa 0 < {lo} < {hi} < Nyquist ({nyq:.4g} Hz)."
        )
    wn = (lo / nyq, hi / nyq)
    b, a = butter(order, wn, btype="band")
    return np.asarray(filtfilt(b, a, s), dtype=np.float64)


def _lowpass_fc_hz():
    """Limite superior do passa-banda ECG (Hz); default 45, intervalo operacional 40–50 Hz."""
    raw = os.environ.get("ECGSIM_LOWPASS_HZ", "45").strip()
    try:
        v = float(raw)
    except ValueError:
        v = 45.0
    return max(40.0, min(v, 50.0))


def preprocess_signal(
    file_path,
    output_path,
    *,
    benchmark: bool = False,
    parallel: bool = False,
    fc_hz: Optional[float] = None,
):
    data = pd.read_csv(file_path)

    t = np.asarray(data.iloc[:, 0].values, dtype=np.float64)
    s = np.asarray(data.iloc[:, 1].values, dtype=np.float64)
    t, t_note = normalize_series_time_seconds(t)
    if t_note:
        print(f"[ECGsim] {os.path.basename(file_path)}: {t_note}")

    # CPU — remoção de tendência
    s = s - np.mean(s)

    # CPU — SciPy passa-banda (destaque QRS; limite sup. = fc de ECGSIM_LOWPASS_HZ / parâmetro)
    fc = float(fc_hz) if fc_hz is not None else _lowpass_fc_hz()
    s_filt = apply_bandpass_butterworth_cpu(t, s, high_hz=fc, low_hz=ECGSIM_BANDPASS_LOW_HZ, order=4)

    # GPU/CPU — normalização vetorial (torch | cupy | numpy)
    s_norm_np = _normalize_vector_gpu(s_filt, benchmark=benchmark, parallel=parallel)

    df_out = pd.DataFrame(
        {
            "tempo": t,
            "sinal": s_norm_np,
        }
    )

    df_out.to_csv(output_path, index=False)


def batch_preprocess(
    input_dir,
    output_dir,
    *,
    benchmark: bool = False,
    parallel: bool = False,
):
    configure_backend()
    os.makedirs(output_dir, exist_ok=True)

    files = list_raw_csv_files(input_dir)
    if not files:
        raise RuntimeError(
            f"Nenhum .csv em {input_dir!r}. Coloque exportações reais do ECGsim antes do pré-processamento."
        )
    _clean_processed_outputs_for_selected_inputs(output_dir, files)

    max_par_env = os.environ.get("ECGSIM_MAX_PARALLEL_FILES", "").strip()
    max_parallel_cap = int(max_par_env) if max_par_env.isdigit() else 8

    workers_env = os.environ.get("ECGSIM_PREPROCESS_WORKERS", "").strip()
    default_workers = min(max_parallel_cap, len(files), (os.cpu_count() or 4))

    use_parallel = (
        parallel
        and len(files) > 1
        and (TORCH_CUDA_AVAILABLE or GPU_AVAILABLE)
    )

    fc_hz = _lowpass_fc_hz()

    def _job(fn):
        in_path = os.path.join(input_dir, fn)
        out_path = os.path.join(output_dir, fn.replace(".csv", "_proc.csv"))
        preprocess_signal(
            in_path,
            out_path,
            benchmark=benchmark,
            parallel=use_parallel,
            fc_hz=fc_hz,
        )
        return fn

    if use_parallel:
        n_workers = int(workers_env) if workers_env.isdigit() else default_workers
        n_workers = max(1, min(n_workers, len(files), max_parallel_cap))
        print(f"Pré-processamento paralelo: {n_workers} workers (até {len(files)} ficheiros).")
        with ThreadPoolExecutor(max_workers=n_workers) as ex:
            futs = [ex.submit(_job, fn) for fn in files]
            for fut in as_completed(futs):
                fn = fut.result()
                print(f"Processado: {fn}")
        if TORCH is not None and TORCH_CUDA_AVAILABLE:
            TORCH.cuda.empty_cache()
    else:
        for fn in files:
            _job(fn)
            print(f"Processado: {fn}")
    print(
        f"[ECGsim] Pré-processamento concluído: {len(files)} ficheiro(s) gravados em "
        f"{os.path.abspath(output_dir)!r}  |  backend={COMPUTE_DEVICE_LABEL}"
    )
