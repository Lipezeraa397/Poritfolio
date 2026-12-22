#!/usr/bin/env python3
"""
Análise TMP (potencial transmembranário) <-> eletrograma alinhados ao export ECGsim.

Fluxo recomendado (sem editar este ficheiro):
  1) No ECGsim: exportar o caso para uma pasta.
  2) No MATLAB (pasta do projeto no path):
       export_ecgsim_aligned('pasta_exportada/export_case', 'analysis_export');
       Opcional — CSV para o pipeline principal:
       export_ecg_lead_csv('pasta_exportada/export_case', 'data_raw/lead_V6.csv', 12);
  3) Neste módulo (obrigatoriamente dados reais do ECGsim):
       python run.py analysis-pa-ecg
       ou: python src/analysis_pa_ecg.py --mat analysis_export/ecgsim_aligned.mat --sensitivity

Variáveis de ambiente relacionadas:
  ECGSIM_LOWPASS_HZ — limite superior do passa-banda ECG (Hz; passa-alto fixo 5 Hz no pré-processamento).
"""

from __future__ import annotations

import argparse
import os
import sys

if sys.platform == "win32":
    for _stream in (sys.stdout, sys.stderr):
        if _stream is not None and hasattr(_stream, "reconfigure"):
            try:
                _stream.reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError, AttributeError):
                pass

from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

import srcpreprocess as pre
from srcanalysis import detect_activation


def load_aligned_mat(path: str) -> Dict[str, Any]:
    """Carrega ecgsim_aligned.mat (v7) gerado por export_ecgsim_aligned.m."""
    try:
        from scipy.io import loadmat
    except ImportError as e:
        raise RuntimeError("Instale scipy para ler .mat (pip install scipy).") from e

    raw = loadmat(path, squeeze_me=True, struct_as_record=False)
    time = np.asarray(raw["time"], dtype=np.float64).ravel()
    time, time_note = pre.normalize_series_time_seconds(time)
    if time_note:
        print(f"[ECGsim] load_aligned_mat({os.path.basename(path)}): {time_note}")
    tmp = np.asarray(raw["TMP"], dtype=np.float64)
    ecg = np.asarray(raw["ECG"], dtype=np.float64)
    if tmp.ndim != 2 or ecg.ndim != 2:
        raise ValueError("TMP e ECG devem ser matrizes 2D.")
    nt = time.size
    if tmp.shape[0] != nt and tmp.shape[1] == nt:
        tmp = tmp.T
    if ecg.shape[0] != nt and ecg.shape[1] == nt:
        ecg = ecg.T
    if tmp.shape[0] != nt or ecg.shape[0] != nt:
        raise ValueError(
            f"Incompatível: len(time)={nt}, TMP{tmp.shape}, ECG{ecg.shape}."
        )
    endo = raw.get("endoVER")
    if endo is not None:
        endo = np.asarray(endo, dtype=np.float64).ravel()
    lead_names = raw.get("leadNames")
    if lead_names is not None:
        try:
            lead_names = [str(x) for x in np.ravel(lead_names).tolist()]
        except Exception:
            lead_names = None
    return {
        "time": time,
        "TMP": tmp,
        "ECG": ecg,
        "endoVER": endo,
        "leadNames": lead_names,
    }


def _preprocess_like_main(t: np.ndarray, s: np.ndarray, fc_hz: float) -> np.ndarray:
    s = np.asarray(s, dtype=np.float64) - np.mean(s)
    s_f = pre.apply_bandpass_butterworth_cpu(
        t, s, high_hz=float(fc_hz), low_hz=pre.ECGSIM_BANDPASS_LOW_HZ, order=4
    )
    return pre._normalize_numpy_cpu(s_f)


def run_sweep(
    data: Dict[str, Any],
    *,
    node_indices: Sequence[int],
    lead_indices: Sequence[int],
    t_window: Optional[Tuple[float, float]],
    tmp_method: str,
    ecg_method: str,
) -> pd.DataFrame:
    t = data["time"]
    tmp = data["TMP"]
    ecg = data["ECG"]
    names = data.get("leadNames") or []
    endo = data.get("endoVER")
    rows: List[Dict[str, Any]] = []
    for vi in node_indices:
        if vi < 0 or vi >= tmp.shape[1]:
            continue
        t_tmp, _, _ = detect_activation(
            t, tmp[:, vi], method=tmp_method, t_window=t_window
        )
        ev = float(endo[vi]) if endo is not None and vi < len(endo) else float("nan")
        for li in lead_indices:
            if li < 0 or li >= ecg.shape[1]:
                continue
            t_ecg, _, _ = detect_activation(
                t, ecg[:, li], method=ecg_method, t_window=t_window
            )
            ln = names[li] if li < len(names) else f"lead_{li}"
            row: Dict[str, Any] = {
                "node": int(vi),
                "lead_index": int(li),
                "lead": ln,
                "t_tmp": float(t_tmp),
                "t_ecg": float(t_ecg),
                "delta_t_ecg_minus_tmp": float(t_ecg - t_tmp),
            }
            if endo is not None:
                row["endoVER"] = ev
            rows.append(row)
    return pd.DataFrame(rows)


def run_sensitivity_ecg(
    t: np.ndarray,
    ecg_col: np.ndarray,
    fc_values: Sequence[float],
    t_window: Optional[Tuple[float, float]],
) -> pd.DataFrame:
    pre.configure_backend()
    rows = []
    for fc in fc_values:
        s_proc = _preprocess_like_main(t, ecg_col, fc)
        t_act, _, _ = detect_activation(
            t, s_proc, method="ecg_argmax_abs_ddt", t_window=t_window
        )
        rows.append({"fc_hz": float(fc), "t_ativacao_s": float(t_act)})
    return pd.DataFrame(rows)


def plot_overlay(
    data: Dict[str, Any],
    node: int,
    lead: int,
    t_window: Optional[Tuple[float, float]],
    out_png: str,
    tmp_method: str,
    ecg_method: str,
) -> None:
    import matplotlib.pyplot as plt

    t = data["time"]
    tmp = data["TMP"][:, node]
    ecg = data["ECG"][:, lead]
    t_tmp, _, _ = detect_activation(t, tmp, method=tmp_method, t_window=t_window)
    t_ecg, _, _ = detect_activation(t, ecg, method=ecg_method, t_window=t_window)

    fig, ax1 = plt.subplots(figsize=(9, 4))
    ax1.plot(t, tmp, color="C0", lw=0.9, label=f"TMP nó {node}")
    ax1.set_ylabel("TMP (u.a.)", color="C0")
    ax1.tick_params(axis="y", labelcolor="C0")
    ax2 = ax1.twinx()
    ax2.plot(t, ecg, color="C3", lw=0.9, alpha=0.85, label=f"ECG lead {lead}")
    ax2.set_ylabel("ECG (u.a.)", color="C3")
    ax2.tick_params(axis="y", labelcolor="C3")
    ax1.axvline(t_tmp, color="C0", ls="--", lw=1.1, alpha=0.8)
    ax1.axvline(t_ecg, color="C3", ls=":", lw=1.1, alpha=0.8)
    ax1.set_xlabel("Tempo (s)")
    ax1.set_title(f"TMP vs ECG (tmp={t_tmp:.4f}s, ecg={t_ecg:.4f}s)")
    ax1.grid(True, alpha=0.25)
    fig.tight_layout()
    os.makedirs(os.path.dirname(out_png) or ".", exist_ok=True)
    fig.savefig(out_png, dpi=120)
    plt.close(fig)


def main(argv: Optional[Sequence[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Análise TMP <-> eletrograma (export ECGsim).")
    p.add_argument(
        "--mat",
        default="",
        help="Caminho para ecgsim_aligned.mat (export MATLAB).",
    )
    p.add_argument(
        "--out-dir",
        default="analysis_export",
        help="Pasta para CSV, figuras e .mat sintético.",
    )
    p.add_argument(
        "--t-window",
        nargs=2,
        type=float,
        metavar=("T0", "T1"),
        default=None,
        help="Janela temporal em segundos (opcional).",
    )
    p.add_argument(
        "--tmp-method",
        default="tmp_argmax_abs_ddt",
        choices=["tmp_argmax_abs_ddt", "ecg_argmax_abs_ddt", "ecg_argmin_ddt"],
    )
    p.add_argument(
        "--ecg-method",
        default="ecg_argmax_abs_ddt",
        choices=["ecg_argmin_ddt", "ecg_argmax_abs_ddt", "tmp_argmax_abs_ddt"],
    )
    p.add_argument(
        "--sensitivity",
        action="store_true",
        help="Varre o limite superior do passa-banda (Hz) na tabela sensitivity_fc_vs_t_ativ.csv.",
    )
    p.add_argument("--max-nodes", type=int, default=12, help="Máx. nós para varrer.")
    p.add_argument("--max-leads", type=int, default=12, help="Máx. leads para varrer.")
    args = p.parse_args(argv)

    out_dir = args.out_dir
    os.makedirs(out_dir, exist_ok=True)

    mat_path = args.mat or os.path.join(out_dir, "ecgsim_aligned.mat")
    if not os.path.isfile(mat_path):
        print(
            f"[ECGsim] ERRO: ficheiro .mat não encontrado: {mat_path}\n"
            "Exporte o caso real no ECGsim e gere ecgsim_aligned.mat com MATLAB "
            "(export_ecgsim_aligned ou matlab/batch_export.m com ECGSIM_CASE_DIR).\n"
            "Não há fallback para dados sintéticos — dados reais são obrigatórios.",
            file=sys.stderr,
        )
        return 1
    print(f"[ECGsim] Origem dos dados: export ECGsim/MATLAB — {os.path.abspath(mat_path)}")
    data = load_aligned_mat(mat_path)

    tw: Tuple[float, float]
    if args.t_window is not None:
        tw = (float(args.t_window[0]), float(args.t_window[1]))
    else:
        tt = np.asarray(data["time"], dtype=np.float64).ravel()
        tw = (float(tt.min()), float(tt.max()))

    nv = data["TMP"].shape[1]
    nl = data["ECG"].shape[1]
    step_n = max(1, nv // max(1, args.max_nodes))
    step_l = max(1, nl // max(1, args.max_leads))
    nodes = list(range(0, nv, step_n))[: args.max_nodes]
    leads = list(range(0, nl, step_l))[: args.max_leads]

    df = run_sweep(
        data,
        node_indices=nodes,
        lead_indices=leads,
        t_window=tw,
        tmp_method=args.tmp_method,
        ecg_method=args.ecg_method,
    )
    csv_path = os.path.join(out_dir, "sweep_delta_t.csv")
    df.to_csv(csv_path, index=False)
    print(f"Varredura: {len(df)} linhas -> {csv_path}")
    if not df.empty:
        print(df.describe(include="all"))

    png_path = os.path.join(out_dir, "overlay_first_node_lead.png")
    plot_overlay(
        data,
        node=nodes[0],
        lead=leads[0],
        t_window=tw,
        out_png=png_path,
        tmp_method=args.tmp_method,
        ecg_method=args.ecg_method,
    )
    print(f"Figura: {png_path}")

    if args.sensitivity:
        fc_vals = [25.0, 50.0, 80.0, 120.0, 180.0]
        dsen = run_sensitivity_ecg(
            data["time"], data["ECG"][:, leads[0]], fc_vals, t_window=tw
        )
        sp = os.path.join(out_dir, "sensitivity_fc_vs_t_ativ.csv")
        dsen.to_csv(sp, index=False)
        print(f"Sensibilidade (lead {leads[0]}): {sp}")
        print(dsen.to_string(index=False))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
