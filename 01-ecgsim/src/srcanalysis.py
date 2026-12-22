# Análise do sinal: derivada ds/dt (np.gradient na janela) e tempo de ativação (QRS).
# Nota: importar o módulo `srcpreprocess` para configure_backend() antes da leitura de CSV.

import os
import re
import time
from typing import Any, Literal, Optional, Tuple

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.signal import find_peaks, savgol_filter

import srcpreprocess as pre


def _ds_to_numpy(ds):
    """Converte resultado da derivada para NumPy para plot."""
    th = pre.TORCH
    if th is not None and isinstance(ds, th.Tensor):
        return ds.detach().cpu().numpy()
    return pre.to_numpy(ds)


def _warn_activation_physiology(t_np: np.ndarray, t_act: float) -> None:
    """Avisa se t_ativação for anómalo para a duração do segmento analisado."""
    if t_np.size < 2:
        return
    span = float(t_np[-1] - t_np[0])
    # Janela curta (p.ex. 0–150 ms): aceitar todo o intervalo de busca do QRS.
    if span <= 0.22:
        phys_lo, phys_hi = 0.0, 0.15
    else:
        phys_lo, phys_hi = 0.05, 0.30
    if span <= 1.2 and (t_act < phys_lo - 1e-9 or t_act > phys_hi + 1e-9):
        print(
            f"[ECGsim] Aviso: t_ativação={t_act:.6f} s fora da faixa fisiológica típica "
            f"({phys_lo:.2f}–{phys_hi:.2f} s) num segmento de {span:.4f} s; "
            "verifique unidades (s vs ms), pré-processamento ou janela temporal."
        )


ActivationMethod = Literal[
    "ecg_argmin_ddt",
    "ecg_argmax_abs_ddt",
    "tmp_argmax_abs_ddt",
    "ecg_qrs_robust",
]


# Janela fisiológica principal para QRS.
DEFAULT_ACTIVATION_T_WINDOW: Tuple[float, float] = (0.02, 0.12)
PHYSIO_VALID_T_RANGE: Tuple[float, float] = (0.01, 0.10)
STRICT_PHYSIO_RANGE: Tuple[float, float] = (0.03, 0.10)
GROUP_CONSISTENCY_MAX_DELTA_S: float = 0.03
SNR_MIN_THRESHOLD: float = 5.0
DERIVATIVE_PEAKS_THRESHOLD: int = 3
GT_MAE_MAX_S: float = 0.010
GT_P95_MAX_S: float = 0.020
GT_MAX_ERROR_S: float = 0.030


def _apply_time_window(
    t_np: np.ndarray,
    s_np: np.ndarray,
    t_window: Optional[Tuple[float, float]],
) -> Tuple[np.ndarray, np.ndarray]:
    if t_window is None:
        return t_np, s_np
    t0, t1 = float(t_window[0]), float(t_window[1])
    mask = (t_np >= t0) & (t_np <= t1)
    if not np.any(mask):
        raise ValueError("t_window não intersecta o vetor temporal.")
    return t_np[mask], s_np[mask]


def _activation_index_from_ds(ds_np: np.ndarray, method: ActivationMethod) -> int:
    if method == "ecg_argmin_ddt":
        return int(np.argmin(ds_np))
    if method in ("ecg_argmax_abs_ddt", "tmp_argmax_abs_ddt"):
        return int(np.argmax(np.abs(ds_np)))
    if method == "ecg_qrs_robust":
        return int(np.argmin(ds_np))
    raise ValueError(f"Método desconhecido: {method!r}")


def _savgol_safe(signal: np.ndarray) -> np.ndarray:
    n = int(signal.size)
    if n < 7:
        return signal
    win = min(11, n if n % 2 == 1 else n - 1)
    if win < 5:
        return signal
    return np.asarray(savgol_filter(signal, window_length=win, polyorder=3), dtype=np.float64)


def _estimate_snr_strict(s_np: np.ndarray) -> float:
    s = np.asarray(s_np, dtype=np.float64).ravel()
    if s.size < 3:
        return 0.0
    s_smooth = _savgol_safe(s)
    residue = s - s_smooth
    peak = float(np.max(np.abs(s))) if s.size else 0.0
    noise = float(np.std(residue))
    if peak <= 0.0:
        return 0.0
    return float(peak / max(noise, 1e-9))


def _count_derivative_peaks(ds_np: np.ndarray) -> int:
    ds = np.asarray(ds_np, dtype=np.float64).ravel()
    if ds.size < 3:
        return 0
    peaks, _ = find_peaks(np.abs(ds))
    return int(len(peaks))


def _validate_intrinsic_signal(t_act: float, snr: float, derivative_peaks: int) -> list[str]:
    reasons: list[str] = []
    if t_act < STRICT_PHYSIO_RANGE[0] or t_act > STRICT_PHYSIO_RANGE[1]:
        reasons.append("out_of_physiological_range")
    if snr < SNR_MIN_THRESHOLD:
        reasons.append("low_snr")
    if derivative_peaks > DERIVATIVE_PEAKS_THRESHOLD:
        reasons.append("unstable_derivative")
    return reasons


def _plot_invalid_signal(file_path: str, reason: str) -> None:
    data = pd.read_csv(file_path)
    t = np.asarray(data["tempo"].values, dtype=np.float64)
    s = np.asarray(data["sinal"].values, dtype=np.float64)
    t_act, ds, t_plot = detect_activation(t, s, benchmark=False)
    ds_plot = _ds_to_numpy(ds)
    t_norm, _ = pre.normalize_series_time_seconds(t)
    t_win, s_win = _apply_time_window(t_norm, s, DEFAULT_ACTIVATION_T_WINDOW)
    if t_win.shape[0] == t_plot.shape[0]:
        s_plot = s_win
    else:
        n = min(int(t_plot.shape[0]), int(s.shape[0]))
        t_plot = t_plot[:n]
        ds_plot = ds_plot[:n]
        s_plot = s[:n]

    plt.figure()
    plt.plot(t_plot, s_plot, label="Sinal")
    plt.plot(t_plot, ds_plot, label="Derivada")
    plt.axvline(t_act, linestyle="--", label="Ativação")
    plt.legend()
    plt.title(f"Inválido: {os.path.basename(file_path)} | {reason}")
    plt.xlabel("Tempo")
    plt.ylabel("Amplitude")
    out_dir = "analysis_export/invalid_plots"
    os.makedirs(out_dir, exist_ok=True)
    stem = os.path.splitext(os.path.basename(file_path))[0]
    out_png = os.path.join(out_dir, f"{stem}_invalid.png")
    plt.savefig(out_png, dpi=120, bbox_inches="tight")
    plt.close()


def _load_ecgsim_aligned_mat(path: str) -> dict[str, Any]:
    try:
        from analysis_pa_ecg import load_aligned_mat as _canonical_load_aligned_mat

        return _canonical_load_aligned_mat(path)
    except Exception:
        try:
            from scipy.io import loadmat
        except ImportError as e:
            raise RuntimeError("Instale scipy para ler .mat (pip install scipy).") from e
        raw = loadmat(path, squeeze_me=True, struct_as_record=False)
        time_arr = np.asarray(raw["time"], dtype=np.float64).ravel()
        time_arr, _ = pre.normalize_series_time_seconds(time_arr)
        tmp = np.asarray(raw["TMP"], dtype=np.float64)
        ecg = np.asarray(raw["ECG"], dtype=np.float64)
        if tmp.ndim != 2 or ecg.ndim != 2:
            raise ValueError("TMP e ECG devem ser matrizes 2D.")
        nt = time_arr.size
        if tmp.shape[0] != nt and tmp.shape[1] == nt:
            tmp = tmp.T
        if ecg.shape[0] != nt and ecg.shape[1] == nt:
            ecg = ecg.T
        if tmp.shape[0] != nt or ecg.shape[0] != nt:
            raise ValueError(f"Incompatível: len(time)={nt}, TMP{tmp.shape}, ECG{ecg.shape}.")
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
            "time": time_arr,
            "TMP": tmp,
            "ECG": ecg,
            "endoVER": endo,
            "leadNames": lead_names,
        }


def _lead_index_from_filename(filename: str, n_leads: int) -> Optional[int]:
    name = os.path.basename(filename).lower()
    m = re.search(r"lead[_\-]?(\d+)", name)
    if m:
        idx = int(m.group(1))
        if 1 <= idx <= n_leads:
            return idx - 1
    m = re.search(r"v([1-6])", name)
    if m:
        idx = int(m.group(1)) - 1
        if 0 <= idx < n_leads:
            return idx
    return None


def _derive_tmp_activation_by_node(time_arr: np.ndarray, tmp: np.ndarray) -> np.ndarray:
    out = np.full(tmp.shape[1], np.nan, dtype=np.float64)
    for vi in range(tmp.shape[1]):
        try:
            t_tmp, _, _ = detect_activation(time_arr, tmp[:, vi], method="tmp_argmax_abs_ddt")
            out[vi] = float(t_tmp)
        except Exception:
            out[vi] = np.nan
    return out


def _derive_regional_tmp_reference(time_arr: np.ndarray, tmp: np.ndarray, endo: Optional[np.ndarray]) -> tuple[float, np.ndarray]:
    t_tmp_nodes = _derive_tmp_activation_by_node(time_arr, tmp)
    finite = np.isfinite(t_tmp_nodes)
    if endo is not None and endo.size == t_tmp_nodes.size:
        region_mask = finite & np.isfinite(endo) & (endo > 0)
        if int(np.sum(region_mask)) < 5:
            region_mask = finite
    else:
        region_mask = finite
    if int(np.sum(region_mask)) == 0:
        return float("nan"), t_tmp_nodes
    return float(np.median(t_tmp_nodes[region_mask])), t_tmp_nodes


def _plot_ground_truth_error_views(df_gt: pd.DataFrame, out_dir: str) -> None:
    if df_gt.empty:
        return
    os.makedirs(out_dir, exist_ok=True)
    abs_err_ms = (df_gt["abs_error"].to_numpy(dtype=np.float64) * 1000.0)
    plt.figure(figsize=(8, 4))
    plt.hist(abs_err_ms[np.isfinite(abs_err_ms)], bins=20)
    plt.title("Histograma do erro absoluto (ms)")
    plt.xlabel("Erro absoluto (ms)")
    plt.ylabel("Contagem")
    plt.tight_layout()
    plt.savefig(os.path.join(out_dir, "ground_truth_error_hist.png"), dpi=120, bbox_inches="tight")
    plt.close()

    t_tmp = df_gt["t_tmp"].to_numpy(dtype=np.float64)
    t_ecg = df_gt["t_ecg"].to_numpy(dtype=np.float64)
    finite = np.isfinite(t_tmp) & np.isfinite(t_ecg)
    if np.any(finite):
        lo = float(np.min(np.concatenate([t_tmp[finite], t_ecg[finite]])))
        hi = float(np.max(np.concatenate([t_tmp[finite], t_ecg[finite]])))
    else:
        lo, hi = 0.0, 1.0
    plt.figure(figsize=(6, 6))
    plt.scatter(t_tmp, t_ecg, alpha=0.75, s=28)
    plt.plot([lo, hi], [lo, hi], "k--", linewidth=1.2)
    plt.title("Scatter t_tmp vs t_ecg")
    plt.xlabel("t_tmp (s)")
    plt.ylabel("t_ecg (s)")
    plt.tight_layout()
    plt.savefig(os.path.join(out_dir, "ground_truth_scatter_ttmp_vs_tecg.png"), dpi=120, bbox_inches="tight")
    plt.close()


def _plot_optional_spatial_error_map(
    t_tmp_nodes: np.ndarray,
    t_tmp_regional: float,
    out_dir: str,
) -> None:
    if not np.isfinite(t_tmp_regional):
        return
    try:
        from srcventricle_tri import resolve_valid_ventricle_tri_mesh
    except Exception:
        return
    case_dir = os.environ.get("ECGSIM_CASE_DIR", "").strip()
    if not case_dir:
        return
    if resolve_valid_ventricle_tri_mesh(case_dir) is None:
        return
    delta_ms = (t_tmp_nodes - t_tmp_regional) * 1000.0
    idx = np.arange(t_tmp_nodes.size, dtype=np.int32)
    finite = np.isfinite(delta_ms)
    if not np.any(finite):
        return
    os.makedirs(out_dir, exist_ok=True)
    plt.figure(figsize=(9, 4))
    plt.scatter(idx[finite], delta_ms[finite], c=delta_ms[finite], s=10, cmap="coolwarm")
    plt.colorbar(label="Erro nodal vs t_tmp_regional (ms)")
    plt.title("Mapa espacial aproximado de erro TMP por nó")
    plt.xlabel("Índice do nó ventricular")
    plt.ylabel("Delta (ms)")
    plt.tight_layout()
    plt.savefig(os.path.join(out_dir, "ground_truth_spatial_error_map.png"), dpi=120, bbox_inches="tight")
    plt.close()


def validate_against_ground_truth(
    validation_df: pd.DataFrame,
    *,
    mat_path: str = "analysis_export/ecgsim_aligned.mat",
    out_dir: str = "analysis_export",
) -> tuple[pd.DataFrame, dict[str, float]]:
    if validation_df.empty:
        empty = pd.DataFrame(columns=["arquivo", "t_ecg", "t_tmp", "delta_t", "abs_error", "status"])
        return empty, {}
    if not os.path.isfile(mat_path):
        print(f"[ECGsim] Aviso: ground truth não encontrado: {mat_path}")
        empty = pd.DataFrame(columns=["arquivo", "t_ecg", "t_tmp", "delta_t", "abs_error", "status"])
        return empty, {}
    gt = _load_ecgsim_aligned_mat(mat_path)
    time_arr = np.asarray(gt["time"], dtype=np.float64).ravel()
    tmp = np.asarray(gt["TMP"], dtype=np.float64)
    lead_names = gt.get("leadNames") or []
    endo = gt.get("endoVER")
    if endo is not None:
        endo = np.asarray(endo, dtype=np.float64).ravel()
    t_tmp_regional, t_tmp_nodes = _derive_regional_tmp_reference(time_arr, tmp, endo)

    rows = []
    n_leads = len(lead_names)
    for _, row in validation_df.iterrows():
        arquivo = str(row["arquivo"])
        t_ecg = float(row["t_act"])
        status = str(row.get("status", "unknown"))
        lead_idx = _lead_index_from_filename(arquivo, n_leads) if n_leads > 0 else None
        if lead_idx is not None and 0 <= lead_idx < n_leads:
            t_tmp = t_tmp_regional
        else:
            t_tmp = t_tmp_regional
        delta_t = float(t_ecg - t_tmp) if np.isfinite(t_tmp) else float("nan")
        rows.append(
            {
                "arquivo": arquivo,
                "t_ecg": t_ecg,
                "t_tmp": float(t_tmp) if np.isfinite(t_tmp) else float("nan"),
                "delta_t": delta_t,
                "abs_error": abs(delta_t) if np.isfinite(delta_t) else float("nan"),
                "status": status,
            }
        )

    df_gt = pd.DataFrame(rows)
    os.makedirs(out_dir, exist_ok=True)
    gt_csv = os.path.join(out_dir, "ground_truth_validation.csv")
    df_gt.to_csv(gt_csv, index=False)

    err = df_gt["abs_error"].to_numpy(dtype=np.float64)
    err = err[np.isfinite(err)]
    if err.size > 0:
        mae = float(np.mean(err))
        rmse = float(np.sqrt(np.mean(np.square(err))))
        p95 = float(np.percentile(err, 95))
        max_err = float(np.max(err))
    else:
        mae = float("nan")
        rmse = float("nan")
        p95 = float("nan")
        max_err = float("nan")
    metrics = {
        "mae_s": mae,
        "rmse_s": rmse,
        "p95_abs_error_s": p95,
        "max_abs_error_s": max_err,
        "accept_mae_lt_10ms": bool(np.isfinite(mae) and mae < GT_MAE_MAX_S),
        "accept_p95_lt_20ms": bool(np.isfinite(p95) and p95 < GT_P95_MAX_S),
        "accept_max_lt_30ms": bool(np.isfinite(max_err) and max_err < GT_MAX_ERROR_S),
    }
    print("\nValidação física (ECG vs TMP):")
    print(metrics)
    _plot_ground_truth_error_views(df_gt, out_dir)
    _plot_optional_spatial_error_map(t_tmp_nodes, t_tmp_regional, out_dir)
    return df_gt, metrics


def _estimate_quality_metrics(t_np: np.ndarray, s_np: np.ndarray, ds_np: np.ndarray) -> dict[str, float]:
    qrs_mask = (t_np >= DEFAULT_ACTIVATION_T_WINDOW[0]) & (t_np <= DEFAULT_ACTIVATION_T_WINDOW[1])
    if np.any(qrs_mask):
        qrs_energy = float(np.mean(np.square(s_np[qrs_mask])))
    else:
        qrs_energy = float(np.mean(np.square(s_np)))
    noise_mask = (t_np < DEFAULT_ACTIVATION_T_WINDOW[0]) | (t_np > DEFAULT_ACTIVATION_T_WINDOW[1])
    noise_std = float(np.std(s_np[noise_mask])) if np.any(noise_mask) else float(np.std(s_np))
    peak = float(np.max(np.abs(s_np))) if s_np.size else 0.0
    snr = (peak / max(noise_std, 1e-9)) if peak > 0 else 0.0
    ds_peak = float(np.max(np.abs(ds_np))) if ds_np.size else 0.0
    return {"qrs_energy": qrs_energy, "noise_std": noise_std, "snr_est": snr, "ds_peak": ds_peak}


def _is_poor_signal_quality(metrics: dict[str, float]) -> bool:
    return (metrics["snr_est"] < 3.0) or (metrics["ds_peak"] < 1e-3)


def detect_activation(
    t,
    s,
    *,
    benchmark: bool = False,
    method: ActivationMethod = "ecg_qrs_robust",
    t_window: Optional[Tuple[float, float]] = None,
):
    """
    Estima instante de ativação (QRS / despolarização) na janela temporal efetiva.

    Por defeito aplica janela (0, 0.15) s após normalização do tempo, depois
    ``np.gradient(s, t)`` e escolhe o índice conforme ``method``.

    method:
      ecg_qrs_robust — principal: argmin(ds/dt) com fallback para argmax(|ds/dt|) se qualidade ruim.
      ecg_argmin_ddt — mínimo de ds/dt.
      ecg_argmax_abs_ddt — máximo de |ds/dt| (fallback/compatibilidade).
      tmp_argmax_abs_ddt — igual a ecg_argmax_abs_ddt (TMP/upstroke).

    t_window: (t_inicio, t_fim); se None, usa DEFAULT_ACTIVATION_T_WINDOW.

    Retorno (t_ativação, derivada_ds, t_analise): eixo temporal = janela efetiva (NumPy).
    """
    pre.configure_backend()

    t_np = np.asarray(t, dtype=np.float64).ravel()
    s_np = np.asarray(s, dtype=np.float64).ravel()
    t_np, note_t = pre.normalize_series_time_seconds(t_np)
    if note_t:
        print(f"[ECGsim] {note_t}")
    eff_window = DEFAULT_ACTIVATION_T_WINDOW if t_window is None else t_window
    t_np, s_np = _apply_time_window(t_np, s_np, eff_window)
    s_smooth = _savgol_safe(s_np)

    t0b = time.perf_counter()
    ds_np = np.gradient(s_smooth, t_np)
    t_cpu_ms = (time.perf_counter() - t0b) * 1000.0
    if benchmark:
        print(f"  [bench] derivada (np.gradient na janela): CPU {t_cpu_ms:.3f} ms")

    # Evitar extremos onde np.gradient costuma inflar |ds/dt| por efeito de borda.
    n = int(ds_np.size)
    metrics = _estimate_quality_metrics(t_np, s_smooth, ds_np)
    effective_method = method
    if method == "ecg_qrs_robust":
        effective_method = "ecg_argmax_abs_ddt" if _is_poor_signal_quality(metrics) else "ecg_argmin_ddt"
    if n > 6:
        margin = max(1, min(5, n // 20))
        sl = slice(margin, n - margin)
        ds_sub = ds_np[sl]
        rel = _activation_index_from_ds(ds_sub, effective_method)
        idx = rel + margin
    else:
        idx = _activation_index_from_ds(ds_np, effective_method)
    t_act = float(t_np[idx])
    ds: np.ndarray = ds_np
    if t_act < PHYSIO_VALID_T_RANGE[0] or t_act > PHYSIO_VALID_T_RANGE[1]:
        print(
            f"[ECGsim] Aviso: t_ativação={t_act:.6f} s fora da faixa válida "
            f"{PHYSIO_VALID_T_RANGE[0]:.2f}–{PHYSIO_VALID_T_RANGE[1]:.2f} s."
        )
    _warn_activation_physiology(t_np, t_act)
    return t_act, ds, t_np


def compare_activation_methods(
    t,
    s,
    *,
    baseline_method: ActivationMethod = "ecg_argmax_abs_ddt",
    compare_method: ActivationMethod = "ecg_argmin_ddt",
    t_window: Optional[Tuple[float, float]] = None,
) -> dict[str, Any]:
    """
    Compara métodos de detecção no mesmo sinal/janela.

    Retorna tempos dos dois métodos e diferenças absolutas/sinalizadas em segundos.
    """
    t_base, _, _ = detect_activation(t, s, method=baseline_method, t_window=t_window)
    t_cmp, _, _ = detect_activation(t, s, method=compare_method, t_window=t_window)
    dt_signed = float(t_cmp - t_base)
    return {
        "baseline_method": baseline_method,
        "compare_method": compare_method,
        "t_base_s": float(t_base),
        "t_compare_s": float(t_cmp),
        "delta_t_signed_s": dt_signed,
        "delta_t_abs_s": abs(dt_signed),
    }


def summarize_activation_deltas(delta_series: np.ndarray) -> dict[str, float]:
    """
    Estatísticas robustas para concordância entre métodos.
    """
    arr = np.asarray(delta_series, dtype=np.float64).ravel()
    arr = arr[np.isfinite(arr)]
    if arr.size == 0:
        return {"mean_abs_s": float("nan"), "p95_abs_s": float("nan"), "max_abs_s": float("nan")}
    abs_arr = np.abs(arr)
    return {
        "mean_abs_s": float(np.mean(abs_arr)),
        "p95_abs_s": float(np.percentile(abs_arr, 95)),
        "max_abs_s": float(np.max(abs_arr)),
    }


def robust_outlier_mask(values: np.ndarray, *, iqr_multiplier: float = 1.5) -> np.ndarray:
    """
    Máscara de outliers via regra do IQR (robusta para poucos pontos).
    """
    arr = np.asarray(values, dtype=np.float64).ravel()
    mask = np.zeros(arr.shape[0], dtype=bool)
    finite = np.isfinite(arr)
    if finite.sum() < 4:
        return mask
    v = arr[finite]
    q1 = np.percentile(v, 25)
    q3 = np.percentile(v, 75)
    iqr = q3 - q1
    if iqr <= 0:
        return mask
    lo = q1 - iqr_multiplier * iqr
    hi = q3 + iqr_multiplier * iqr
    idx = np.where(finite)[0]
    mask[idx] = (v < lo) | (v > hi)
    return mask


def analyze_file(
    file_path,
    *,
    show_plot: bool = True,
    benchmark: bool = False,
    return_details: bool = False,
):
    pre.configure_backend()

    data = pd.read_csv(file_path)

    t = np.asarray(data["tempo"].values, dtype=np.float64)
    s = np.asarray(data["sinal"].values, dtype=np.float64)

    t_act, ds, t_plot = detect_activation(t, s, benchmark=benchmark)

    if show_plot:
        ds_plot = _ds_to_numpy(ds)
        # Alinha o sinal à mesma janela temporal usada em detect_activation
        # para evitar mismatch entre x (t_plot) e y (sinal completo).
        t_norm, _ = pre.normalize_series_time_seconds(t)
        t_win, s_win = _apply_time_window(t_norm, s, DEFAULT_ACTIVATION_T_WINDOW)
        if t_win.shape[0] == t_plot.shape[0]:
            s_plot = s_win
        else:
            # Fallback defensivo em caso de diferenças numéricas inesperadas.
            n = min(int(t_plot.shape[0]), int(s.shape[0]))
            t_plot = t_plot[:n]
            ds_plot = ds_plot[:n]
            s_plot = s[:n]

        plt.figure()
        plt.plot(t_plot, s_plot, label="Sinal")
        plt.plot(t_plot, ds_plot, label="Derivada")
        plt.axvline(t_act, linestyle="--", label="Ativação")
        plt.legend()
        plt.title(f"Análise: {os.path.basename(file_path)}")
        plt.xlabel("Tempo")
        plt.ylabel("Amplitude")
        # Por defeito grava PNG (nao bloqueia o pipeline). ECGSIM_INTERACTIVE_ANALYSIS=1 restaura plt.show().
        if os.environ.get("ECGSIM_INTERACTIVE_ANALYSIS", "0").strip() == "1":
            plt.show()
        else:
            plot_dir = os.environ.get(
                "ECGSIM_ANALYSIS_PLOT_DIR", "analysis_export/plots"
            )
            os.makedirs(plot_dir, exist_ok=True)
            stem = os.path.splitext(os.path.basename(file_path))[0]
            out_png = os.path.join(plot_dir, f"{stem}_analise.png")
            plt.savefig(out_png, dpi=120, bbox_inches="tight")
            plt.close()

    if not return_details:
        return t_act
    return {
        "arquivo": os.path.basename(file_path),
        "file_path": file_path,
        "t_act": float(t_act),
        "snr": _estimate_snr_strict(s),
        "derivative_peaks": _count_derivative_peaks(_ds_to_numpy(ds)),
    }


def batch_analysis(input_dir, *, benchmark: bool = False, show_plot: bool = True):
    pre.configure_backend()

    rows: list[dict[str, Any]] = []
    processed_files = sorted(
        file
        for file in os.listdir(input_dir)
        if file.lower().endswith("_proc.csv")
    )

    for file in processed_files:
        path = os.path.join(input_dir, file)
        if benchmark:
            print(f"[bench] {file}")
        result = analyze_file(
            path,
            show_plot=show_plot,
            benchmark=benchmark,
            return_details=True,
        )
        intrinsic_reasons = _validate_intrinsic_signal(
            result["t_act"],
            result["snr"],
            result["derivative_peaks"],
        )
        rows.append(
            {
                "arquivo": file,
                "file_path": path,
                "t_act": float(result["t_act"]),
                "snr": float(result["snr"]),
                "derivative_peaks": int(result["derivative_peaks"]),
                "reasons": intrinsic_reasons,
            }
        )

    df = pd.DataFrame(rows)
    t_med = float("nan")
    if not df.empty:
        base_valid_mask = df["reasons"].map(len) == 0
        valid_before_group = df.loc[base_valid_mask, "t_act"].to_numpy(dtype=np.float64)
        if valid_before_group.size > 0:
            t_med = float(np.median(valid_before_group))
            df["desvio_em_relacao_mediana"] = (df["t_act"] - t_med).abs()
            inconsistent_mask = df["desvio_em_relacao_mediana"] > GROUP_CONSISTENCY_MAX_DELTA_S
            for idx in df.index[inconsistent_mask]:
                reasons = list(df.at[idx, "reasons"])
                if "inconsistent_with_group" not in reasons:
                    reasons.append("inconsistent_with_group")
                df.at[idx, "reasons"] = reasons
        else:
            df["desvio_em_relacao_mediana"] = np.nan
        df["status"] = np.where(df["reasons"].map(len) == 0, "valid", "invalid")
        df["reason"] = df["reasons"].map(lambda rs: "|".join(rs))
    else:
        df["desvio_em_relacao_mediana"] = pd.Series(dtype=np.float64)
        df["status"] = pd.Series(dtype=str)
        df["reason"] = pd.Series(dtype=str)

    os.makedirs("analysis_export", exist_ok=True)
    export_df = pd.DataFrame(
        {
            "arquivo": df.get("arquivo", pd.Series(dtype=str)),
            "t_act": df.get("t_act", pd.Series(dtype=np.float64)),
            "status": df.get("status", pd.Series(dtype=str)),
            "reason": df.get("reason", pd.Series(dtype=str)),
            "snr": df.get("snr", pd.Series(dtype=np.float64)),
            "desvio_em_relacao_mediana": df.get(
                "desvio_em_relacao_mediana",
                pd.Series(dtype=np.float64),
            ),
        }
    )
    report_path = "analysis_export/validation_report.csv"
    export_df.to_csv(report_path, index=False)

    valid_df = df[df["status"] == "valid"].copy() if not df.empty else pd.DataFrame()
    if not valid_df.empty:
        valid_t = valid_df["t_act"].to_numpy(dtype=np.float64)
        std_valid = float(np.std(valid_t))
        min_valid = float(np.min(valid_t))
        max_valid = float(np.max(valid_t))
        mean_valid = float(np.mean(valid_t))
        outliers_mask = robust_outlier_mask(valid_t)
        zero_outliers = int(np.sum(outliers_mask)) == 0
    else:
        std_valid = float("nan")
        min_valid = float("nan")
        max_valid = float("nan")
        mean_valid = float("nan")
        zero_outliers = False

    n_total = int(len(df))
    n_valid = int(len(valid_df))
    valid_ratio = (n_valid / n_total) if n_total > 0 else 0.0
    success_std = bool(np.isfinite(std_valid) and std_valid < 0.02)
    success_range = bool(np.isfinite(min_valid) and np.isfinite(max_valid) and min_valid >= 0.03 and max_valid <= 0.08)
    success_ratio = valid_ratio >= 0.70

    print("\nEstatísticas (somente válidos):")
    print(
        {
            "n_total": n_total,
            "n_valid": n_valid,
            "valid_ratio": valid_ratio,
            "mean": mean_valid,
            "std": std_valid,
            "min": min_valid,
            "max": max_valid,
            "success_std_lt_0_02": success_std,
            "success_range_0_03_0_08": success_range,
            "success_zero_outliers": zero_outliers,
            "success_n_valid_ge_70pct": success_ratio,
        }
    )

    if show_plot and not df.empty:
        for _, row in df[df["status"] == "invalid"].iterrows():
            _plot_invalid_signal(row["file_path"], row["reason"] or "invalid")
    print("\nResumo:")
    print(export_df)
    print(
        f"[ECGsim] Análise em lote: {len(rows)} ficheiro(s) processado(s); "
        f"válidos={n_valid}; relatório={report_path}; "
        f"backend={pre.COMPUTE_DEVICE_LABEL}"
    )
    gt_df, _ = validate_against_ground_truth(export_df)
    if not gt_df.empty:
        print(
            f"[ECGsim] Validação ground truth: {len(gt_df)} linha(s); "
            "relatório=analysis_export/ground_truth_validation.csv"
        )
    return export_df
