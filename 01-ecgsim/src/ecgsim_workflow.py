#!/usr/bin/env python3
"""
Ferramentas de metadados do pipeline ECGsim e digitalização manual de sinal a partir de imagem.

Comandos:
  python run.py workflow sync [--out caminho.json]
      Agrega parâmetros do ambiente, do caso em ECGSIM_CASE_DIR e do ecgsim_aligned.mat
      (se existir) e grava analysis_export/ecgsim_run_params.json para o dashboard.

  python run.py workflow digitize --image grafico.png [--output data_raw/ecg_extraido.csv] [--points 50]
      Abre uma janela Matplotlib: clique ao longo do traçado; grava CSV com colunas tempo,sinal.
      Requer ambiente gráfico (não serve em servidor sem display).

  python run.py workflow pick-case
      Imprime uma linha com o caminho do export MATLAB-pronto (stdout). Código 2 se não houver.

  python run.py workflow try-print-valid-case
      Imprime o caminho canónico se já existir caso válido (export mínimo ECGsim 3.0.1; aceita pasta invólucro com um único filho; ver path_has_full_export_for_matlab).
      Código 0 ok, 1 falha (ex.: ECGSIM_SKIP_DASHBOARD_SETUP sem dados), 3 é preciso abrir o dashboard e wait-case.

  python run.py workflow wait-case [--timeout-sec 7200] [--interval-sec 2]
      Espera export mínimo resolvível via ecgsim_case_dir.txt, ECGSIM_CASE_DIR ou
      case_dir_resolvido recente em analysis_export/ecgsim_run_params.json; imprime o caminho (stdout) e sai 0.

  python run.py workflow refecg-sync
      Converte ecgs/*.refECG do caso para data_raw/refecg_*.csv (tempo,sinal). Variáveis: ECGSIM_REFECG_FS,
      ECGSIM_REFECG_LEAD, ECGSIM_REFECG_SYNC_FORCE (ver refecg_io.py).

Não invoca o executável ECGsim.exe (GUI); use o ECGsim para exportar o caso e depois sync.

O ``src/main.py`` e ``run.py full`` / ``analysis-pa-ecg`` usam ``ensure_aligned_mat_for_case``
(em ``srcpreprocess``) para alinhar ``ecgsim_aligned.mat`` ao caso e ``purge_non_case_files``
para manter em ``data_raw/`` / ``data_processed/`` apenas CSVs derivados do caso
(``ecgsim_aligned_lead_*.csv`` e ``refecg_*.csv``).
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import sys
import time
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import srcpreprocess as _pre
from ecgsim_paths import repo_root_str


def _project_root() -> str:
    return repo_root_str()


def _win_console_utf8() -> None:
    if sys.platform == "win32":
        for stream in (sys.stdout, sys.stderr):
            if stream is not None and hasattr(stream, "reconfigure"):
                try:
                    stream.reconfigure(encoding="utf-8", errors="replace")
                except (OSError, ValueError, AttributeError):
                    pass


def _path_rel_to_repo(root: str, path: str) -> str:
    """Caminho POSIX relativo ao repositório, ou vazio; se fora do repo mantém absoluto normalizado."""
    if not (path or "").strip():
        return ""
    ap = os.path.abspath(os.path.expanduser(path))
    try:
        r = os.path.abspath(root)
        if ap == r:
            return "."
        sep = os.sep
        if ap.startswith(r + sep):
            return os.path.relpath(ap, r).replace("\\", "/")
    except (OSError, ValueError):
        pass
    return ap.replace("\\", "/")


def collect_ecgsim_run_params() -> Dict[str, Any]:
    """Lê estado atual do disco/ambiente relevante para o dashboard e para o MATLAB."""
    import srcventricle_tri as _vt

    root = _project_root()
    case = os.environ.get("ECGSIM_CASE_DIR", "").strip()
    if case:
        ap0 = os.path.abspath(os.path.expanduser(case))
        if os.path.isdir(ap0):
            r = _pre.try_resolve_ecgsim_case_dir(case)
            if r:
                case = r
                os.environ["ECGSIM_CASE_DIR"] = case
    try:
        from ecgsim_run_log import run_log_path as _run_log_path

        _rlp = _run_log_path() or ""
    except ImportError:
        _rlp = ""
    out: Dict[str, Any] = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "project_root": ".",
        "ECGSIM_CASE_DIR": case,
        "run_log_path": _path_rel_to_repo(root, _rlp) if _rlp else "",
        "ECGSIM_MODEL_DIR": os.environ.get("ECGSIM_MODEL_DIR", "").strip(),
        "ECGSIM_VENTRICLE_TRI_FALLBACK": os.environ.get("ECGSIM_VENTRICLE_TRI_FALLBACK", "heart.tri").strip()
        or "heart.tri",
        "ECGSIM_VENTRICLE_MESH_ALT": os.environ.get("ECGSIM_VENTRICLE_MESH_ALT", "").strip(),
        "ECGSIM_LOWPASS_HZ": os.environ.get("ECGSIM_LOWPASS_HZ", "50").strip() or "50",
        "ECGSIM_BANDPASS_LOW_HZ": float(getattr(_pre, "ECGSIM_BANDPASS_LOW_HZ", 5.0)),
        "ECGSIM_REFECG_FS": os.environ.get("ECGSIM_REFECG_FS", "1000").strip() or "1000",
        "ECGSIM_REFECG_LEAD": os.environ.get("ECGSIM_REFECG_LEAD", "").strip(),
        "ECGSIM_REFECG_SYNC_FORCE": os.environ.get("ECGSIM_REFECG_SYNC_FORCE", "0").strip(),
        "ECGSIM_PREFER_ALIGNED_MAT_CSV": os.environ.get("ECGSIM_PREFER_ALIGNED_MAT_CSV", "1").strip(),
        "ECGSIM_VECTOR_ENGINE": os.environ.get("ECGSIM_VECTOR_ENGINE", "auto").strip(),
        "ECGSIM_PARALLEL_PREPROCESS": os.environ.get("ECGSIM_PARALLEL_PREPROCESS", "0").strip(),
        "ECGSIM_BENCHMARK": os.environ.get("ECGSIM_BENCHMARK", "0").strip(),
    }
    if case and os.path.isdir(os.path.abspath(os.path.expanduser(case))):
        cap = os.path.abspath(os.path.expanduser(case))
        out["case_dir_resolved"] = cap
        md = os.path.join(cap, "model")
        canon = _vt.canonical_ventricle_tri_path(cap)
        out["ventricle_tri_canonical_path"] = canon
        out["model_ventricle_tri"] = os.path.isfile(os.path.join(md, "ventricle.tri"))
        out["ventricle_tri_mbf_valid"] = _vt.case_dir_has_valid_canonical_ventricle_tri(cap)
        _resolved = _vt.resolve_valid_ventricle_tri_mesh(cap)
        out["ventricle_tri_resolved_path"] = _resolved[0] if _resolved else ""
        out["ventricle_tri_resolved_basename"] = (
            os.path.basename(_resolved[0]) if _resolved and _resolved[0] else ""
        )
        out["ventricle_tri_searched_paths"] = _vt.format_searched_paths_lines(root, cap)
        if out["model_ventricle_tri"] and not out["ventricle_tri_mbf_valid"]:
            try:
                _vt.validate_mbf_tri_mesh(canon)
                out["ventricle_tri_error"] = ""
            except ValueError as exc:
                out["ventricle_tri_error"] = str(exc)
        else:
            out["ventricle_tri_error"] = ""
        try:
            out["model_files_sample"] = sorted(os.listdir(md))[:50]
        except OSError as exc:
            out["model_files_sample"] = [f"<erro: {exc}>"]
        out["has_ventricular_beats"] = os.path.isdir(
            os.path.join(cap, "ventricular_beats", "beat1")
        )
        out["ecgsim3_minimal_export"] = _vt.case_dir_has_minimal_ecgsim3_export(cap)
    else:
        out["case_dir_resolved"] = ""
        out["model_ventricle_tri"] = False
        out["ventricle_tri_mbf_valid"] = False
        out["ventricle_tri_canonical_path"] = ""
        out["ventricle_tri_resolved_path"] = ""
        out["ventricle_tri_resolved_basename"] = ""
        out["ventricle_tri_searched_paths"] = ""
        out["ventricle_tri_error"] = ""
        out["model_files_sample"] = []
        out["has_ventricular_beats"] = False
        out["ecgsim3_minimal_export"] = False

    mat_path = os.path.join(root, "analysis_export", "ecgsim_aligned.mat")
    out["ecgsim_aligned_mat_exists"] = os.path.isfile(mat_path)
    out["ecgsim_aligned_mat"] = (
        "analysis_export/ecgsim_aligned.mat" if out["ecgsim_aligned_mat_exists"] else ""
    )
    marker_case = os.path.join(root, "analysis_export", "ecgsim_aligned_case.txt")
    out["ecgsim_aligned_case_txt_exists"] = os.path.isfile(marker_case)
    out["ecgsim_aligned_case_txt"] = (
        "analysis_export/ecgsim_aligned_case.txt" if out["ecgsim_aligned_case_txt_exists"] else ""
    )
    if out["ecgsim_aligned_mat_exists"]:
        try:
            import numpy as np
            from scipy.io import loadmat

            raw = loadmat(mat_path, squeeze_me=True, struct_as_record=False)
            d = raw.get("dt_s", None)
            if d is not None:
                out["aligned_dt_s"] = float(np.asarray(d).ravel()[0])
            if "time" in raw:
                out["aligned_nt"] = int(np.asarray(raw["time"]).size)
            if "TMP" in raw:
                out["aligned_tmp_shape"] = list(np.asarray(raw["TMP"]).shape)
            if "ECG" in raw:
                out["aligned_ecg_shape"] = list(np.asarray(raw["ECG"]).shape)
        except Exception as exc:
            out["aligned_mat_read_error"] = repr(exc)

    try:
        _pre.configure_backend()
        out["vector_engine_resolved"] = _pre.VECTOR_ENGINE
        out["compute_device_label"] = _pre.COMPUTE_DEVICE_LABEL
        out["torch_cuda_available"] = bool(_pre.TORCH_CUDA_AVAILABLE)
        out["cupy_gpu_active"] = bool(_pre.GPU_AVAILABLE)
    except Exception as exc:
        out["backend_probe_error"] = repr(exc)

    raw_dir = os.path.join(root, "data_raw")
    if os.path.isdir(raw_dir):
        out["data_raw_refecg_csv_count"] = len(glob.glob(os.path.join(raw_dir, "refecg_*.csv")))
        out["data_raw_aligned_lead_csv_count"] = len(
            glob.glob(os.path.join(raw_dir, "ecgsim_aligned_lead_*.csv"))
        )
    else:
        out["data_raw_refecg_csv_count"] = 0
        out["data_raw_aligned_lead_csv_count"] = 0

    return out


def _read_ecgsim_case_txt_line(root: str) -> str:
    path = os.path.join(root, "ecgsim_case_dir.txt")
    if not os.path.isfile(path):
        return ""
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                s = line.strip()
                if s.startswith("\ufeff"):
                    s = s[1:].strip()
                if s and not s.startswith("#"):
                    return s
    except OSError:
        return ""
    return ""


def path_has_full_export_for_matlab(path: str) -> bool:
    """Export utilizável: model/, ecgs/, user.source e ≥1 .refECG (ECGsim 3.0.1 mínimo), na pasta ou num único filho."""
    if not (path or "").strip():
        return False
    return _pre.try_resolve_ecgsim_case_dir(path.strip()) is not None


def _case_dir_resolved_from_run_params_if_fresh(root: str, since: float) -> str:
    """
    case_dir_resolved em analysis_export/ecgsim_run_params.json só se getmtime(jp) >= since.
    O `since` passado por wait-case é time.time()-30s para tolerar arranque lento do
    subprocess e ainda rejeitar JSON muito antigo.
    """
    jp = os.path.join(root, "analysis_export", "ecgsim_run_params.json")
    if not os.path.isfile(jp):
        return ""
    try:
        mt = os.path.getmtime(jp)
    except OSError:
        return ""
    if mt < float(since):
        return ""
    try:
        with open(jp, encoding="utf-8") as fh:
            data = json.load(fh)
        return (data.get("case_dir_resolved") or "").strip()
    except (OSError, json.JSONDecodeError, TypeError, AttributeError):
        return ""


def _wait_case_pick_candidate_line(root: str, since: float) -> tuple[str, str]:
    """
    Primeira fonte com export mínimo válido: ecgsim_case_dir.txt, ECGSIM_CASE_DIR,
    ou case_dir_resolved recente em ecgsim_run_params.json (gravado pelo sync após
    «Guardar pasta no projeto» no dashboard).

    Devolve (caminho, etiqueta) ou ("", "none").
    """
    txt_line = _read_ecgsim_case_txt_line(root).strip()
    env_line = os.environ.get("ECGSIM_CASE_DIR", "").strip()
    json_line = _case_dir_resolved_from_run_params_if_fresh(root, since)
    for label, cand in (("txt", txt_line), ("env", env_line), ("json", json_line)):
        if cand and path_has_full_export_for_matlab(cand):
            return cand, label
    if txt_line:
        return txt_line, "txt"
    if env_line:
        return env_line, "env"
    if json_line:
        return json_line, "json"
    return "", "none"


def try_print_valid_case() -> int:
    """
    Saída 0: imprime caminho absoluto (stdout).
    Saída 1: falha irrecuperável (ex. modo skip sem caso).
    Saída 3: abrir dashboard de configuração e depois wait-case.
    """
    root = _project_root()
    env = os.environ.get("ECGSIM_CASE_DIR", "").strip()
    if path_has_full_export_for_matlab(env):
        cap = _pre.try_resolve_ecgsim_case_dir(env)
        assert cap is not None
        os.environ["ECGSIM_CASE_DIR"] = cap
        if os.path.abspath(os.path.expanduser(env.strip())) != cap:
            print(
                "[ECGsim] Pasta invólucro resolvida para o export ECGsim 3.0.1 (único caso por baixo).",
                file=sys.stderr,
                flush=True,
            )
        print(cap, flush=True)
        return 0
    line = _read_ecgsim_case_txt_line(root)
    if path_has_full_export_for_matlab(line):
        cap = _pre.try_resolve_ecgsim_case_dir(line.strip())
        assert cap is not None
        os.environ["ECGSIM_CASE_DIR"] = cap
        if os.path.abspath(os.path.expanduser(line.strip())) != cap:
            print(
                "[ECGsim] ecgsim_case_dir.txt: pasta invólucro resolvida para o export canónico.",
                file=sys.stderr,
                flush=True,
            )
        print(cap, flush=True)
        return 0
    if os.environ.get("ECGSIM_SKIP_DASHBOARD_SETUP", "").strip() == "1":
        ready = _pre.filter_matlab_ready_case_dirs(_pre.discover_case_exports_in_project(root))
        if not ready:
            print(
                "[ECGsim] ECGSIM_SKIP_DASHBOARD_SETUP=1 mas não há export MATLAB-pronto "
                "(model, ecgs, user.source, .refECG) em ECGSIM_CASE_DIR, ecgsim_case_dir.txt nem no projeto.",
                file=sys.stderr,
            )
            return 1
        p = _pre.pick_export_case_dir_among_candidates(root, ready)
        print(p, flush=True)
        return 0
    return 3


def wait_case_cmd(timeout_sec: float, interval_sec: float) -> int:
    """
    Espera export mínimo ECGsim 3.x tornar-se resolvível a partir de:
    ecgsim_case_dir.txt, ECGSIM_CASE_DIR, ou case_dir_resolvido recente em
    analysis_export/ecgsim_run_params.json (pós-sync no dashboard).
    Imprime o caminho canónico em stdout.
    """
    root = _project_root()
    deadline = time.monotonic() + max(5.0, float(timeout_sec))
    interval_sec = max(0.3, float(interval_sec))
    last_msg = 0.0
    # Tolerância: o sync grava JSON antes de wait-case ler; o arranque do processo Python
    # (imports) pode atrasar ~1–5 s o 1º poll — mtime do JSON não pode ficar "antes" de since.
    # 30 s cobre cold start sem aceitar JSON de sessões antigas (mtime << agora).
    wait_since_wall = time.time() - 30.0
    print(
        "[ECGsim] A aguardar export mínimo ECGsim 3.x (user.source + .refECG) via "
        "ecgsim_case_dir.txt, ECGSIM_CASE_DIR ou ecgsim_run_params.json recente…",
        file=sys.stderr,
        flush=True,
    )
    while time.monotonic() < deadline:
        line, _src = _wait_case_pick_candidate_line(root, wait_since_wall)
        if path_has_full_export_for_matlab(line):
            cap = _pre.try_resolve_ecgsim_case_dir(line.strip())
            assert cap is not None
            os.environ["ECGSIM_CASE_DIR"] = cap
            print(cap, flush=True)
            return 0
        time.sleep(interval_sec)
        now = time.monotonic()
        if now - last_msg >= 20.0:
            print(
                "[ECGsim] Ainda a aguardar… Guarde no dashboard («Guardar pasta no projeto»), "
                "defina ECGSIM_CASE_DIR, ou aguarde o sync gravar ecgsim_run_params.json.",
                file=sys.stderr,
                flush=True,
            )
            last_msg = now
    line, _ = _wait_case_pick_candidate_line(root, wait_since_wall)
    if (line or "").strip():
        print(
            f"[ECGsim] wait-case: tempo esgotado. Último caminho lido (export ainda inválido ou incompleto): "
            f"{line[:240]!r}",
            file=sys.stderr,
            flush=True,
        )
    else:
        print(
            "[ECGsim] wait-case: tempo esgotado — ainda sem ecgsim_case_dir.txt, ECGSIM_CASE_DIR nem "
            "ecgsim_run_params.json recente com export mínimo.",
            file=sys.stderr,
            flush=True,
        )
    return 1


def pick_case_dir_line() -> int:
    """
    Resolve e imprime o caminho do caso (uma linha, stdout). Saída 2 se não encontrado
    ou se os exports existentes forem incompletos (falta export mínimo ECGsim 3.x).
    Adequado a caminhos Unicode (run.py / batch evitam for /f em Python -c).
    """
    root = _project_root()
    path = _pre.try_resolve_case_dir_from_bundled_cases(root)
    if path:
        if path_has_full_export_for_matlab(path):
            print(path, flush=True)
            return 0
        print(
            "[ECGsim] Export encontrado mas incompleto (falta user.source ou .refECG em ecgs/).",
            file=sys.stderr,
        )
        return 2
    if _pre.discover_case_exports_in_project(root):
        return 2
    print(
        "[ECGsim] Nenhuma pasta com model\\ e ecgs\\ encontrada sob a raiz do projeto. "
        "Coloque o export do ECGsim dentro do projeto, defina ECGSIM_CASE_SCAN_DEPTH (1–12) "
        "ou crie ecgsim_case_dir.txt / ECGSIM_CASE_DIR.",
        file=sys.stderr,
    )
    return 2


def write_run_params_json(path_json: Optional[str] = None) -> str:
    root = _project_root()
    path_json = path_json or os.path.join(root, "analysis_export", "ecgsim_run_params.json")
    os.makedirs(os.path.dirname(path_json), exist_ok=True)
    data = collect_ecgsim_run_params()
    with open(path_json, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
    print(f"[ECGsim] Metadados gravados em: {path_json}")
    return path_json


def digitize_signal_from_image(
    image_path: str,
    out_csv: str,
    *,
    n_points: int = 50,
    normalize_time_to_unit: bool = True,
) -> None:
    """
    Digitaliza pontos ao longo de uma imagem de ECG (matplotlib).

    O eixo horizontal da imagem é mapeado para `tempo` (normalizado 0–1 por defeito);
    o vertical para `sinal` (coordenada em pixels, invertida para crescer “para cima”).
    """
    _win_console_utf8()
    import matplotlib.image as mpimg
    import matplotlib.pyplot as plt
    import numpy as np
    import pandas as pd

    if not os.path.isfile(image_path):
        raise FileNotFoundError(image_path)
    img = mpimg.imread(image_path)
    plt.figure(figsize=(12, 5))
    plt.imshow(img)
    plt.title("Clique ao longo do traçado (ordem temporal →)")
    pts = plt.ginput(int(n_points), timeout=0, show_clicks=True)
    plt.close()
    if len(pts) < 2:
        raise RuntimeError("São necessários pelo menos dois cliques.")
    points = np.asarray(pts, dtype=np.float64)
    t = points[:, 0].copy()
    s = points[:, 1].copy()
    if normalize_time_to_unit:
        t = t - np.min(t)
        mx = float(np.max(t))
        if mx > 1e-12:
            t = t / mx
    df = pd.DataFrame({"tempo": t, "sinal": s})
    out_abs = os.path.abspath(out_csv)
    os.makedirs(os.path.dirname(out_abs) or ".", exist_ok=True)
    df.to_csv(out_abs, index=False)
    print(f"[ECGsim] CSV gravado: {out_abs} ({len(t)} amostras).")


def main() -> int:
    _win_console_utf8()
    p = argparse.ArgumentParser(
        description="Workflow ECGsim: metadados, refECG→CSV, digitalização por imagem e espera pelo caso."
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("sync", help="Grava analysis_export/ecgsim_run_params.json")
    sp.add_argument(
        "--out",
        default="",
        help="Caminho alternativo para o JSON (opcional).",
    )

    sub.add_parser(
        "pick-case",
        help="Imprime o caminho do export MATLAB/pronto (mínimo ECGsim 3.x); saída 2 se inválido.",
    )

    sub.add_parser(
        "try-print-valid-case",
        help="Resolve caso válido (stdout) ou código 3 se precisar do dashboard + wait-case.",
    )

    wp = sub.add_parser(
        "wait-case",
        help="Espera ecgsim_case_dir.txt com export completo; imprime caminho no stdout.",
    )
    wp.add_argument("--timeout-sec", type=float, default=7200.0, help="Tempo máximo de espera (por defeito 7200).")
    wp.add_argument("--interval-sec", type=float, default=2.0, help="Intervalo entre leituras (por defeito 2).")

    dp = sub.add_parser("digitize", help="Extrair série tempo,sinal a partir de imagem (janela interativa).")
    dp.add_argument("--image", required=True, help="PNG/JPG com o gráfico do ECG.")
    dp.add_argument(
        "--output",
        default=os.path.join("data_raw", "ecg_extraido.csv"),
        help="CSV de saída (colunas tempo,sinal).",
    )
    dp.add_argument("--points", type=int, default=50, help="Número máximo de cliques.")
    dp.add_argument(
        "--no-normalize-time",
        action="store_true",
        help="Manter coordenada horizontal em pixels em vez de normalizar 0–1.",
    )

    sub.add_parser(
        "refecg-sync",
        help="Converte ecgs/*.refECG do caso para data_raw/ (refecg_*.csv, tempo,sinal).",
    )

    args = p.parse_args()
    from ecgsim_run_log import start_run_log

    _lp = start_run_log(_project_root(), f"workflow_{args.cmd}")
    if _lp:
        # stderr: run.py captura stdout de try-print-valid-case / wait-case para ficheiro temporário.
        print(f"[ECGsim] Log desta execução: {_lp}", file=sys.stderr, flush=True)

    if args.cmd == "pick-case":
        return pick_case_dir_line()
    if args.cmd == "try-print-valid-case":
        return try_print_valid_case()
    if args.cmd == "wait-case":
        return wait_case_cmd(args.timeout_sec, args.interval_sec)
    if args.cmd == "sync":
        out_path = args.out.strip() or None
        write_run_params_json(out_path)
        return 0
    if args.cmd == "digitize":
        digitize_signal_from_image(
            args.image,
            args.output,
            n_points=max(2, int(args.points)),
            normalize_time_to_unit=not bool(args.no_normalize_time),
        )
        return 0
    if args.cmd == "refecg-sync":
        from refecg_io import sync_refecg_csvs_from_project_root

        return int(sync_refecg_csvs_from_project_root(_project_root()))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
