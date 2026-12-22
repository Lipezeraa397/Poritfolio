#!/usr/bin/env python3
"""
Análise comparativa de ECG: ritmo sinusal vs fibrilação atrial.

- Filtro passa-banda Butterworth 0.5–40 Hz
- Detecção de picos R (scipy.signal.find_peaks)
- Intervalos RR e SDNN
- Figuras em alta resolução (300 dpi) para relatório LaTeX
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import signal as sp_signal
import matplotlib.pyplot as plt


@dataclass
class ECGSeries:
    """Sinal de ECG com tempo e amostras filtradas."""

    label: str
    time_s: np.ndarray
    raw: np.ndarray
    filtered: np.ndarray
    r_peaks_idx: np.ndarray
    rr_s: np.ndarray
    sdnn_s: float
    fs_hz: float


def bandpass_butterworth(
    sig: np.ndarray,
    fs: float,
    low_hz: float = 0.5,
    high_hz: float = 40.0,
    order: int = 4,
) -> np.ndarray:
    """Filtro passa-banda Butterworth zero-phase (filtfilt)."""
    nyq = 0.5 * fs
    low = max(low_hz / nyq, 1e-6)
    high = min(high_hz / nyq, 0.999)
    if low >= high:
        raise ValueError(
            f"Faixa inválida para fs={fs} Hz: ajuste low/high ou aumente fs."
        )
    b, a = sp_signal.butter(order, [low, high], btype="band")
    return sp_signal.filtfilt(b, a, sig.astype(float))


def estimate_fs_from_time(t: np.ndarray) -> float:
    """Estima frequência de amostragem a partir do vetor de tempo."""
    dt = np.diff(t.astype(float))
    med = float(np.median(dt))
    if med <= 0:
        raise ValueError("Vetor de tempo não monotônico ou inválido.")
    return 1.0 / med


def detect_r_peaks(ecg: np.ndarray, fs: float) -> np.ndarray:
    """
    Detecção simples de picos R: distância mínima ~300 ms e limiar adaptativo.
    Usa energia da derivada (Pan-Tompkins simplificado) para reduzir falsos picos.
    """
    dx = np.diff(ecg, prepend=ecg[0])
    env = dx * dx
    win = max(int(0.03 * fs), 1)
    kernel = np.ones(win) / win
    env = np.convolve(env, kernel, mode="same")

    # Distância mínima ~300 ms (até ~200 bpm); integração suavizada aproxima janela PT
    min_dist = int(0.3 * fs)
    med = float(np.median(env))
    mad = float(np.median(np.abs(env - med))) + 1e-12
    height = med + 4.0 * 1.4826 * mad  # robusto a outliers
    peaks, _ = sp_signal.find_peaks(
        env,
        height=height,
        distance=min_dist,
        prominence=0.25 * (np.percentile(env, 95) - med),
    )
    refined: list[int] = []
    search = int(0.06 * fs)
    for p in peaks:
        lo = max(0, p - search)
        hi = min(len(ecg) - 1, p + search)
        seg = ecg[lo : hi + 1]
        refined.append(lo + int(np.argmax(np.abs(seg))))  # pico R típico dominante
    refined_arr = np.unique(refined)
    # Remover duplicatas muito próximas (ex.: T ondulado)
    if len(refined_arr) > 1:
        keep = [int(refined_arr[0])]
        for idx in refined_arr[1:]:
            if idx - keep[-1] >= min_dist:
                keep.append(int(idx))
        refined_arr = np.array(keep, dtype=int)
    return refined_arr


def rr_and_sdnn(r_idx: np.ndarray, time_s: np.ndarray) -> tuple[np.ndarray, float]:
    if len(r_idx) < 2:
        return np.array([]), float("nan")
    t_r = time_s[r_idx]
    rr = np.diff(t_r)
    if len(rr) < 2:
        sdnn = float("nan")
    else:
        sdnn = float(np.std(rr, ddof=1))
    return rr, sdnn


def load_ecg_csv(
    path: Path,
    time_col: str | None,
    signal_col: str,
    fs: float | None,
) -> tuple[np.ndarray, np.ndarray, float]:
    df = pd.read_csv(path)
    if signal_col not in df.columns:
        raise ValueError(f"Coluna de sinal '{signal_col}' não encontrada em {path}. Colunas: {list(df.columns)}")

    y = df[signal_col].to_numpy(dtype=float)

    if time_col is not None:
        if time_col not in df.columns:
            raise ValueError(f"Coluna de tempo '{time_col}' não encontrada em {path}.")
        t = df[time_col].to_numpy(dtype=float)
        fs_est = estimate_fs_from_time(t)
        return t, y, fs_est

    if fs is None:
        raise ValueError("Sem coluna de tempo: informe --fs (Hz).")
    t = np.arange(len(y), dtype=float) / fs
    return t, y, float(fs)


def build_series(
    label: str,
    time_s: np.ndarray,
    raw: np.ndarray,
    fs: float,
    low_hz: float,
    high_hz: float,
) -> ECGSeries:
    filt = bandpass_butterworth(raw, fs, low_hz=low_hz, high_hz=high_hz)
    r_idx = detect_r_peaks(filt, fs)
    rr, sdnn = rr_and_sdnn(r_idx, time_s)
    return ECGSeries(
        label=label,
        time_s=time_s,
        raw=raw,
        filtered=filt,
        r_peaks_idx=r_idx,
        rr_s=rr,
        sdnn_s=sdnn,
        fs_hz=fs,
    )


def spectrum_positive_freqs(sig: np.ndarray, fs: float) -> tuple[np.ndarray, np.ndarray]:
    n = len(sig)
    if n < 4:
        return np.array([]), np.array([])
    yf = np.fft.rfft(sig * np.hanning(n))
    freqs = np.fft.rfftfreq(n, d=1.0 / fs)
    mag = np.abs(yf)
    return freqs, mag


def plot_time_comparison(
    normal: ECGSeries,
    afib: ECGSeries,
    t_window_s: float,
    out_path: Path,
    dpi: int,
) -> None:
    fig, axes = plt.subplots(2, 1, figsize=(11, 6), sharex=True, constrained_layout=True)

    def window_mask(t: np.ndarray) -> np.ndarray:
        t0 = float(t[0])
        return (t >= t0) & (t <= t0 + t_window_s)

    for ax, s, is_afib in [
        (axes[0], normal, False),
        (axes[1], afib, True),
    ]:
        m = window_mask(s.time_s)
        t = s.time_s[m] - s.time_s[m][0] if np.any(m) else s.time_s[: int(s.fs_hz * t_window_s)]
        y = s.filtered[m] if np.any(m) else s.filtered[: len(t)]
        ax.plot(t, y, color="black", linewidth=0.8, label="ECG filtrado (0.5–40 Hz)")

        rp = s.r_peaks_idx[np.isin(s.r_peaks_idx, np.where(m)[0])]
        if len(rp) == 0 and np.any(m):
            idx_m = np.where(m)[0]
            rp = s.r_peaks_idx[(s.r_peaks_idx >= idx_m[0]) & (s.r_peaks_idx <= idx_m[-1])]
        t_r = s.time_s[rp] - (s.time_s[m][0] if np.any(m) else s.time_s[0])
        ax.scatter(t_r, s.filtered[rp], color="red", s=18, zorder=5, label="Picos R")

        ax.set_ylabel("Amplitude (u.a.)")
        ax.set_title(s.label)
        ax.grid(True, alpha=0.3)
        ax.legend(loc="upper right", fontsize=8)

        if is_afib:
            ax.annotate(
                "Oscilações de linha de base (ondas f);\nsem onda P organizada",
                xy=(0.02, 0.95),
                xycoords="axes fraction",
                fontsize=9,
                verticalalignment="top",
                bbox=dict(boxstyle="round", facecolor="wheat", alpha=0.85),
            )
            if len(rp) >= 2:
                dt = np.diff(s.time_s[rp])
                irreg = f"Intervalos R–R irregulares\n(ex.: {dt[0]*1000:.0f} ms, {dt[1]*1000:.0f} ms, …)"
                ax.annotate(
                    irreg,
                    xy=(0.98, 0.12),
                    xycoords="axes fraction",
                    fontsize=9,
                    ha="right",
                    bbox=dict(boxstyle="round", facecolor="lightcyan", alpha=0.9),
                )

    axes[-1].set_xlabel("Tempo (s)")
    fig.suptitle("Comparação de sinais no tempo", fontsize=12, fontweight="bold")
    fig.savefig(out_path, dpi=dpi)
    plt.close(fig)


def _hist_bins_ms(rr_ms: np.ndarray, default: int = 40) -> int | np.ndarray:
    """Evita erro do numpy quando o intervalo RR é quase constante."""
    if len(rr_ms) == 0:
        return default
    rmin, rmax = float(np.min(rr_ms)), float(np.max(rr_ms))
    span = rmax - rmin
    if span < 1e-6:
        center = 0.5 * (rmin + rmax)
        return np.linspace(center - 15, center + 15, default + 1)
    return min(default, max(10, len(rr_ms)))


def plot_rr_histogram(
    normal: ECGSeries,
    afib: ECGSeries,
    out_path: Path,
    dpi: int,
) -> None:
    fig, ax = plt.subplots(figsize=(9, 5), constrained_layout=True)
    if np.isfinite(normal.sdnn_s) and len(normal.rr_s) > 0:
        rr_n = normal.rr_s * 1000
        bins_n = _hist_bins_ms(rr_n)
        ax.hist(
            rr_n,
            bins=bins_n,
            alpha=0.65,
            label=f"Ritmo sinusal (SDNN = {normal.sdnn_s*1000:.1f} ms)",
            color="steelblue",
            density=True,
        )
    if np.isfinite(afib.sdnn_s) and len(afib.rr_s) > 0:
        rr_a = afib.rr_s * 1000
        bins_a = _hist_bins_ms(rr_a)
        ax.hist(
            rr_a,
            bins=bins_a,
            alpha=0.65,
            label=f"Fibrilação atrial (SDNN = {afib.sdnn_s*1000:.1f} ms)",
            color="coral",
            density=True,
        )
    ax.set_xlabel("Intervalo RR (ms)")
    ax.set_ylabel("Densidade")
    ax.set_title("Histograma dos intervalos RR")
    ax.legend()
    ax.grid(True, alpha=0.3)
    fig.savefig(out_path, dpi=dpi)
    plt.close(fig)


def plot_fft_comparison(
    normal: ECGSeries,
    afib: ECGSeries,
    t_window_s: float,
    out_path: Path,
    dpi: int,
    band_lo: float,
    band_hi: float,
) -> None:
    fig, ax = plt.subplots(figsize=(10, 5), constrained_layout=True)

    for s, color, name in [
        (normal, "steelblue", "Ritmo sinusal"),
        (afib, "coral", "Fibrilação atrial"),
    ]:
        nmax = min(len(s.filtered), int(s.fs_hz * t_window_s))
        seg = s.filtered[:nmax]
        f, mag = spectrum_positive_freqs(seg, s.fs_hz)
        if len(f) == 0:
            continue
        ax.plot(f, mag, color=color, linewidth=0.9, label=name)

    ax.axvspan(band_lo, band_hi, color="gray", alpha=0.2, label=f"Banda {band_lo:.0f}–{band_hi:.0f} Hz")
    ax.set_xlim(0, min(50.0, 0.5 * normal.fs_hz))
    ax.set_xlabel("Frequência (Hz)")
    ax.set_ylabel("|FFT| (u.a.)")
    ax.set_title("Espectro (FFT) — sinais filtrados")
    ax.legend(loc="upper right", fontsize=9)
    ax.grid(True, alpha=0.3)
    fig.savefig(out_path, dpi=dpi)
    plt.close(fig)


def print_summary(name: str, s: ECGSeries) -> None:
    n = len(s.r_peaks_idx)
    if len(s.rr_s) > 0:
        mean_rr = float(np.mean(s.rr_s))
        hr = 60.0 / mean_rr if mean_rr > 0 else float("nan")
    else:
        mean_rr = float("nan")
        hr = float("nan")
    sdnn_ms = s.sdnn_s * 1000 if np.isfinite(s.sdnn_s) else float("nan")
    print(f"\n=== {name} ===")
    print(f"  fs estimada/usada: {s.fs_hz:.2f} Hz")
    print(f"  N picos R: {n}")
    print(f"  RR médio: {mean_rr*1000:.2f} ms" if np.isfinite(mean_rr) else "  RR médio: —")
    print(f"  FC média: {hr:.1f} bpm" if np.isfinite(hr) else "  FC média: —")
    print(f"  SDNN: {sdnn_ms:.2f} ms" if np.isfinite(sdnn_ms) else "  SDNN: —")


def _gaussian_qrs(t: np.ndarray, t_center: float, amp: float = 1.0, width_s: float = 0.025) -> np.ndarray:
    """Um complexo QRS aproximado por Gaussiana (um pico R por batimento)."""
    return amp * np.exp(-0.5 * ((t - t_center) / width_s) ** 2)


def generate_demo_data(
    duration_s: float = 12.0,
    fs: float = 360.0,
    seed: int = 42,
) -> tuple[tuple[np.ndarray, np.ndarray], tuple[np.ndarray, np.ndarray]]:
    """Gera ECG sintético: sinusal regular (~72 bpm) vs FA irregular + ondas f."""
    rng = np.random.default_rng(seed)
    t = np.arange(0, duration_s, 1.0 / fs)
    n = len(t)

    # Ritmo sinusal: ~72 bpm com pequena variabilidade fisiológica (VRC)
    rr_mean = 60.0 / 72.0
    beat_times_list: list[float] = [rr_mean * 0.5]
    while beat_times_list[-1] < duration_s:
        beat_times_list.append(beat_times_list[-1] + rr_mean + rng.uniform(-0.012, 0.012))
    beat_times = np.array(beat_times_list[:-1], dtype=float)
    normal = np.zeros(n)
    for bt in beat_times:
        normal += _gaussian_qrs(t, bt, amp=1.0, width_s=0.022)
    normal += 0.06 * np.sin(2 * np.pi * 1.0 * t)  # onda P / baseline lenta muito simplificada
    normal += 0.02 * rng.standard_normal(n)

    # FA: tempos de ativação ventricular irregulares (lognormal) + ondas f em 4–8 Hz
    mean_rr = 60.0 / 95.0
    gaps = rng.lognormal(mean=np.log(mean_rr), sigma=0.35, size=int(duration_s / mean_rr) + 5)
    beat_times_af: list[float] = []
    cur = 0.4
    for g in gaps:
        if cur >= duration_s:
            break
        beat_times_af.append(cur)
        cur += float(g)
    afib = np.zeros(n)
    for bt in beat_times_af:
        afib += _gaussian_qrs(t, bt, amp=0.95, width_s=0.02)
    f_waves = 0.32 * np.sin(2 * np.pi * 6.0 * t) + 0.22 * np.sin(2 * np.pi * 4.2 * t + 0.7)
    afib += f_waves + 0.025 * rng.standard_normal(n)

    return (t, normal), (t, afib)


def main() -> int:
    parser = argparse.ArgumentParser(description="Análise ECG normal vs fibrilação atrial.")
    parser.add_argument("--normal", type=Path, help="CSV ritmo sinusal")
    parser.add_argument("--afib", type=Path, help="CSV fibrilação atrial")
    parser.add_argument("--time-col", type=str, default=None, help="Nome da coluna de tempo (s)")
    parser.add_argument("--signal-col", type=str, default="ecg", help="Coluna do sinal ECG")
    parser.add_argument("--fs", type=float, default=None, help="Fs (Hz) se não houver coluna de tempo")
    parser.add_argument("--demo", action="store_true", help="Usar dados sintéticos (sem CSV)")
    parser.add_argument("--demo-fs", type=float, default=360.0, help="Fs dos dados demo")
    parser.add_argument("--window", type=float, default=8.0, help="Janela de visualização (s) no início")
    parser.add_argument("--out-dir", type=Path, default=Path("outputs/figures"), help="Pasta das figuras")
    parser.add_argument("--dpi", type=int, default=300, help="Resolução das figuras")
    parser.add_argument("--low-hz", type=float, default=0.5, help="Corte inferior passa-banda")
    parser.add_argument("--high-hz", type=float, default=40.0, help="Corte superior passa-banda")
    parser.add_argument("--fft-band-lo", type=float, default=3.0, help="Início banda destacada FFT")
    parser.add_argument("--fft-band-hi", type=float, default=9.0, help="Fim banda destacada FFT")
    args = parser.parse_args()

    out_dir = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.demo:
        (t_n, y_n), (t_a, y_a) = generate_demo_data(fs=args.demo_fs)
        normal = build_series("Ritmo sinusal (saudável)", t_n, y_n, args.demo_fs, args.low_hz, args.high_hz)
        afib = build_series("Fibrilação atrial", t_a, y_a, args.demo_fs, args.low_hz, args.high_hz)
    else:
        if not args.normal or not args.afib:
            print("Informe --normal e --afib ou use --demo.", file=sys.stderr)
            return 2
        t_n, y_n, fs_n = load_ecg_csv(args.normal, args.time_col, args.signal_col, args.fs)
        t_a, y_a, fs_a = load_ecg_csv(args.afib, args.time_col, args.signal_col, args.fs)
        normal = build_series("Ritmo sinusal (saudável)", t_n, y_n, fs_n, args.low_hz, args.high_hz)
        afib = build_series("Fibrilação atrial", t_a, y_a, fs_a, args.low_hz, args.high_hz)

    print_summary("Ritmo sinusal", normal)
    print_summary("Fibrilação atrial", afib)

    plot_time_comparison(
        normal,
        afib,
        t_window_s=args.window,
        out_path=out_dir / "01_sinais_tempo.png",
        dpi=args.dpi,
    )
    plot_rr_histogram(normal, afib, out_path=out_dir / "02_histograma_rr.png", dpi=args.dpi)
    plot_fft_comparison(
        normal,
        afib,
        t_window_s=args.window,
        out_path=out_dir / "03_fft.png",
        dpi=args.dpi,
        band_lo=args.fft_band_lo,
        band_hi=args.fft_band_hi,
    )

    print(f"\nFiguras salvas em: {out_dir.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
