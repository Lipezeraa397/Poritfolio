"""
Métricas estatísticas e comparações adicionais para sinais ECGsim (CSV tempo/sinal).

Complementa ``srcanalysis`` com indicadores de qualidade e concordância entre métodos.
"""

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

import srcpreprocess as pre
from srcanalysis import (
    DEFAULT_ACTIVATION_T_WINDOW,
    compare_activation_methods,
    detect_activation,
    robust_outlier_mask,
)


def signal_quality_metrics(t: np.ndarray, s: np.ndarray) -> Dict[str, float]:
    """Métricas descritivas do sinal bruto (antes/depois da janela QRS)."""
    t_np = np.asarray(t, dtype=np.float64).ravel()
    s_np = np.asarray(s, dtype=np.float64).ravel()
    n = min(t_np.size, s_np.size)
    if n < 2:
        return {
            "n_samples": float(n),
            "duration_s": 0.0,
            "fs_est_hz": 0.0,
            "rms": 0.0,
            "ptp": 0.0,
            "energy": 0.0,
            "baseline_drift_est": 0.0,
        }
    t_np = t_np[:n]
    s_np = s_np[:n]
    duration = float(t_np[-1] - t_np[0])
    fs_est = float((n - 1) / duration) if duration > 1e-9 else 0.0
    s0 = s_np - float(np.mean(s_np))
    rms = float(np.sqrt(np.mean(np.square(s0))))
    ptp = float(np.max(s_np) - np.min(s_np))
    energy = float(np.sum(np.square(s0)))
    # Deriva da linha de tendência linear como proxy de baseline drift
    drift = 0.0
    if n >= 8 and duration > 1e-9:
        try:
            coef = np.polyfit(t_np, s_np, 1)
            line = np.polyval(coef, t_np)
            drift = float(np.std(s_np - line))
        except (np.linalg.LinAlgError, ValueError):
            drift = 0.0
    return {
        "n_samples": float(n),
        "duration_s": duration,
        "fs_est_hz": fs_est,
        "rms": rms,
        "ptp": ptp,
        "energy": energy,
        "baseline_drift_est": drift,
    }


def per_file_deep_metrics(csv_path: str) -> Dict[str, Any]:
    """Uma linha de métricas + tempos de ativação por método."""
    fn = os.path.basename(csv_path)
    try:
        data = pd.read_csv(csv_path)
        t = np.asarray(data["tempo"].values, dtype=np.float64)
        s = np.asarray(data["sinal"].values, dtype=np.float64)
    except Exception as exc:
        return {"arquivo": fn, "ok": False, "error": str(exc)}

    qm = signal_quality_metrics(t, s)
    try:
        t_rob, _, _ = detect_activation(t, s, benchmark=False, method="ecg_qrs_robust")
        t_min, _, _ = detect_activation(t, s, benchmark=False, method="ecg_argmin_ddt")
        t_maxabs, _, _ = detect_activation(t, s, benchmark=False, method="ecg_argmax_abs_ddt")
        cmp = compare_activation_methods(
            t,
            s,
            baseline_method="ecg_argmax_abs_ddt",
            compare_method="ecg_argmin_ddt",
            t_window=DEFAULT_ACTIVATION_T_WINDOW,
        )
    except Exception as exc:
        return {"arquivo": fn, "ok": False, "error": str(exc), **{f"q_{k}": v for k, v in qm.items()}}

    return {
        "arquivo": fn,
        "ok": True,
        "t_act_robust_s": float(t_rob),
        "t_act_argmin_ddt_s": float(t_min),
        "t_act_argmax_abs_s": float(t_maxabs),
        "delta_argmax_argmin_s": float(abs(t_maxabs - t_min)),
        "delta_signed_base_cmp_s": float(cmp["delta_t_signed_s"]),
        "q_rms": qm["rms"],
        "q_ptp": qm["ptp"],
        "q_fs_est_hz": qm["fs_est_hz"],
        "q_duration_s": qm["duration_s"],
        "q_baseline_drift_est": qm["baseline_drift_est"],
        "q_energy": qm["energy"],
    }


def batch_deep_metrics_for_csv_dir(proc_dir: str) -> pd.DataFrame:
    """Agrega ``per_file_deep_metrics`` para todos os .csv numa pasta."""
    if not os.path.isdir(proc_dir):
        return pd.DataFrame()
    names = sorted(f for f in os.listdir(proc_dir) if f.lower().endswith(".csv"))
    rows: List[Dict[str, Any]] = []
    for name in names:
        path = os.path.join(proc_dir, name)
        rows.append(per_file_deep_metrics(path))
    return pd.DataFrame(rows)


def correlation_across_files(
    proc_dir: str,
    *,
    max_files: int = 24,
) -> Tuple[pd.DataFrame, List[str]]:
    """
    Matriz de correlação de Pearson entre sinais (interpolação linear para grelha comum).
    Limita número de ficheiros para custo computacional em Streamlit.
    """
    if not os.path.isdir(proc_dir):
        return pd.DataFrame(), []
    names = sorted(f for f in os.listdir(proc_dir) if f.lower().endswith(".csv"))[:max_files]
    series_list: List[Tuple[str, np.ndarray]] = []
    t_common: Optional[np.ndarray] = None
    for name in names:
        path = os.path.join(proc_dir, name)
        try:
            data = pd.read_csv(path)
            t = np.asarray(data["tempo"].values, dtype=np.float64).ravel()
            s = np.asarray(data["sinal"].values, dtype=np.float64).ravel()
        except Exception:
            continue
        if t.size < 4:
            continue
        s = s - float(np.mean(s))
        if t_common is None:
            t_common = np.linspace(float(t[0]), float(t[-1]), num=min(512, t.size))
        s_i = np.interp(t_common, t, s)
        series_list.append((name, s_i))
    labels = [x[0] for x in series_list]
    if len(series_list) < 2 or t_common is None:
        return pd.DataFrame(), labels
    mat = np.stack([x[1] for x in series_list], axis=1)
    corr = np.corrcoef(mat.T)
    return pd.DataFrame(corr, index=labels, columns=labels), labels


def sensitivity_lowpass_grid(
    t: np.ndarray,
    s: np.ndarray,
    fc_values: Optional[List[float]] = None,
) -> pd.DataFrame:
    """
    Varre ``ECGSIM_LOWPASS_HZ`` em valores de fc e mede alteração do tempo de ativação (método argmax|ds|).
    """
    if fc_values is None:
        fc_values = [20.0, 35.0, 50.0, 80.0, 120.0]
    t = np.asarray(t, dtype=np.float64).ravel()
    s = np.asarray(s, dtype=np.float64).ravel()
    rows = []
    for fc in fc_values:
        s0 = s - float(np.mean(s))
        try:
            s_f = pre.apply_bandpass_butterworth_cpu(
                t,
                s0,
                high_hz=float(fc),
                low_hz=pre.ECGSIM_BANDPASS_LOW_HZ,
                order=4,
            )
            s_n = pre._normalize_numpy_cpu(s_f)
            t_act, _, _ = detect_activation(
                t, s_n, benchmark=False, method="ecg_argmax_abs_ddt"
            )
            rows.append({"fc_hz": float(fc), "t_ativacao_s": float(t_act)})
        except Exception as exc:
            rows.append({"fc_hz": float(fc), "t_ativacao_s": float("nan"), "error": str(exc)})
    return pd.DataFrame(rows)
