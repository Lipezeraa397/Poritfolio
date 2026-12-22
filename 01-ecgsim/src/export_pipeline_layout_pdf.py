#!/usr/bin/env python3
"""
Gera PDF com o layout do sistema, a cadeia de processamento, metadados do disco,
inventário do export ECGsim, cálculos de t_ativação por CSV processado, gráficos
matplotlib (sinal + ds/dt) e incorporação dos PNG em analysis_export/plots/.

Uso:
  python export_pipeline_layout_pdf.py
  python export_pipeline_layout_pdf.py --out caminho/relatorio.pdf

Dependência: matplotlib (já em requirements.txt).
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import sys
import textwrap
from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd
from textwrap import fill

if sys.platform == "win32":
    for _stream in (sys.stdout, sys.stderr):
        if _stream is not None and hasattr(_stream, "reconfigure"):
            try:
                _stream.reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError, AttributeError):
                pass


def _project_root() -> str:
    from ecgsim_paths import repo_root_str

    return repo_root_str()


def _para(lines: list[str], width: int = 92) -> str:
    return "\n".join(fill(line, width=width) if line.strip() else "" for line in lines)


def _draw_flowchart_page(fig) -> None:
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 12)
    ax.axis("off")
    ax.set_facecolor("#f8fafc")

    from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

    def box(x, y, w, h, text, fc="#e0e7ff", ec="#4338ca"):
        p = FancyBboxPatch(
            (x, y),
            w,
            h,
            boxstyle="round,pad=0.02,rounding_size=0.15",
            facecolor=fc,
            edgecolor=ec,
            linewidth=1.2,
        )
        ax.add_patch(p)
        ax.text(
            x + w / 2,
            y + h / 2,
            text,
            ha="center",
            va="center",
            fontsize=8,
            wrap=True,
        )

    def arrow(x1, y1, x2, y2):
        a = FancyArrowPatch(
            (x1, y1),
            (x2, y2),
            arrowstyle="-|>",
            mutation_scale=12,
            color="#334155",
            linewidth=1.0,
        )
        ax.add_patch(a)

    ax.text(5, 11.4, "Fluxo principal (CSV)", ha="center", fontsize=11, fontweight="bold", color="#0f172a")

    # Top row: sources
    box(0.4, 9.5, 2.8, 1.1, "ECGsim\nexport caso", fc="#fef3c7", ec="#b45309")
    box(3.6, 9.5, 2.8, 1.1, "data_raw\n*.csv", fc="#dcfce7", ec="#166534")
    box(6.8, 9.5, 2.8, 1.1, "digitize (opcional)\nimagem -> CSV", fc="#fce7f3", ec="#9d174d")

    arrow(3.2, 10.05, 3.55, 10.05)
    arrow(6.4, 10.05, 6.75, 10.05)

    # Preprocess chain
    box(
        1.2,
        7.4,
        7.6,
        1.0,
        "Pré-processamento (srcpreprocess)\n"
        "tempo → DC → Butterw. 4ª ordem → norm (numpy|torch|cupy)",
    )
    arrow(5, 9.5, 5, 8.42)

    box(2.0, 5.7, 6.0, 1.0, "data_processed / *_proc.csv")
    arrow(5, 7.4, 5, 6.72)

    box(
        1.0,
        3.8,
        8.0,
        1.2,
        "Análise (srcanalysis)\n"
        "ds/dt (np.gradient na janela QRS) → t_ativação (|ds/dt| máx. por defeito)",
    )
    arrow(5, 5.7, 5, 5.02)

    box(2.2, 2.0, 5.6, 1.0, "Plots PNG / dashboard Streamlit")
    arrow(5, 3.8, 5, 3.02)

    ax.text(5, 0.9, "Ramo paralelo: MATLAB → ecgsim_aligned.mat → analysis_pa_ecg.py (mesmo passa-banda + norm + detect_activation)", ha="center", fontsize=8, color="#475569")


def _a4_inches() -> tuple[float, float]:
    # A4 em polegadas (matplotlib figsize usa inches)
    return (8.27, 11.69)


def _draw_ecg_paper_grid(ax, *, x0: float, x1: float, y0: float, y1: float) -> None:
    """
    Grelha tipo papel de ECG:
    - linhas pequenas (1 mm) mais claras
    - linhas grandes (5 mm) ligeiramente mais fortes
    """
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    # Não usar background vermelho saturado; ficar subtil para leitura.
    small = "#fee2e2"  # vermelho muito claro
    big = "#fca5a5"    # vermelho claro
    # 1 mm ~ 0.03937 in — mas aqui trabalhamos em coordenadas de dados; usamos subdivisões relativas.
    # Estratégia: dividir o intervalo em 50 partes e destacar cada 5.
    nx = 50
    ny = 40
    xs = np.linspace(x0, x1, nx + 1)
    ys = np.linspace(y0, y1, ny + 1)
    for i, x in enumerate(xs):
        ax.axvline(x, color=big if (i % 5 == 0) else small, lw=0.8 if (i % 5 == 0) else 0.4, zorder=0)
    for j, y in enumerate(ys):
        ax.axhline(y, color=big if (j % 5 == 0) else small, lw=0.8 if (j % 5 == 0) else 0.4, zorder=0)


def _fig_ecg_report_cover(
    plt,
    *,
    title: str,
    generated_utc: str,
    project_root: str,
    case_dir: str | None,
    lead_label: str,
    t: np.ndarray | None,
    s: np.ndarray | None,
) -> Any:
    """
    Capa em estilo relatório de ECG (A4):
    - cabeçalho com campos (tipo laudo)
    - faixa de ECG com grelha
    """
    fig = plt.figure(figsize=_a4_inches())
    fig.patch.set_facecolor("#ffffff")
    # Cabeçalho
    axh = fig.add_axes([0.06, 0.78, 0.88, 0.18])
    axh.axis("off")
    axh.text(0.0, 0.98, title, fontsize=18, fontweight="bold", color="#0f172a", va="top")
    axh.text(0.0, 0.70, "Relatório em formato A4 — export automático do dashboard ECGsim", fontsize=10, color="#475569", va="top")
    fields = [
        ("Data/Hora (UTC)", generated_utc),
        ("Projeto (raiz)", project_root),
        ("Caso ECGsim", (case_dir or "(não resolvido)")),
        ("Derivação / sinal", lead_label or "(seleção do dashboard)"),
    ]
    y = 0.44
    for k, v in fields:
        axh.text(0.0, y, f"{k}:", fontsize=10, color="#334155", va="top", fontweight="bold")
        axh.text(0.22, y, str(v), fontsize=9.2, color="#0f172a", va="top", family="monospace")
        y -= 0.18

    # Faixa ECG (papel milimetrado)
    ax = fig.add_axes([0.06, 0.12, 0.88, 0.60])
    ax.set_facecolor("#fffafa")
    if t is None or s is None or len(t) < 2:
        ax.axis("off")
        ax.text(0.5, 0.5, "Sem sinal disponível para a capa.", ha="center", fontsize=12, color="#64748b")
        return fig

    t = np.asarray(t, dtype=np.float64).ravel()
    s = np.asarray(s, dtype=np.float64).ravel()
    n = min(t.size, s.size)
    t = t[:n]
    s = s[:n]

    # recorte ~ 10 s (ou todo se menor)
    t0 = float(t[0])
    t1 = float(t[-1])
    span = t1 - t0
    target = 10.0
    if span > target:
        mask = (t >= t0) & (t <= (t0 + target))
        t = t[mask]
        s = s[mask]

    # normalização visual (não altera dados, só para caber bem)
    s0 = float(np.median(s)) if s.size else 0.0
    s = s - s0
    p = float(np.max(np.abs(s))) if s.size else 1.0
    if p > 1e-12:
        s = s / p

    xmin, xmax = float(t.min()), float(t.max())
    ymin, ymax = -1.4, 1.4
    _draw_ecg_paper_grid(ax, x0=xmin, x1=xmax, y0=ymin, y1=ymax)
    ax.plot(t, s, color="#0f172a", lw=1.1, zorder=2)
    ax.set_title("Traçado (pré-processado) — visualização tipo ECG", fontsize=12, color="#0f172a", pad=10)
    ax.set_xlabel("Tempo (s)")
    ax.set_ylabel("Amplitude (normalizada)")
    for spine in ax.spines.values():
        spine.set_color("#cbd5e1")
    ax.tick_params(colors="#334155", labelsize=9)
    return fig


def _load_mbf_tri(path: str) -> tuple[np.ndarray, np.ndarray]:
    """
    Carrega um ficheiro MBF .tri (ASCII ou binário) em arrays numpy:
    - vertices: (N, 3)
    - faces: (M, 3) índices 0-based
    Compatível com `loadtri.m` usado pelo ECGsim.
    """
    import struct

    with open(path, "rb") as f:
        head = f.read(8)
    if head == b";;mbftri":
        # binário
        with open(path, "rb") as f:
            _ = f.read(8)  # magic
            chunk = f.read(1 + 4 + 3 + 4 + 4 + 1 + 4 + 4)
            off = 0
            off += 1
            _hs = struct.unpack_from("<i", chunk, off)[0]
            off += 4
            off += 3
            npnt = struct.unpack_from("<i", chunk, off)[0]
            off += 4
            nc = struct.unpack_from("<i", chunk, off)[0]
            off += 4
            off += 1
            ndhk = struct.unpack_from("<i", chunk, off)[0]
            off += 4
            nv = struct.unpack_from("<i", chunk, off)[0]
            off += 4
            pnt = np.fromfile(f, dtype="<f8", count=nc * npnt).reshape((nc, npnt)).T
            vertices = pnt[:, 1:4].astype(np.float64, copy=False)
            faces = np.zeros((0, 3), dtype=np.int64)
            if ndhk > 0:
                dhk = np.fromfile(f, dtype="<i4", count=nv * ndhk).reshape((nv, ndhk)).T
                tri = dhk[:, 1:4].astype(np.int64, copy=False) + 1  # loadtri.m faz +1
                faces = tri - 1  # matplotlib quer 0-based
        return vertices, faces

    # ASCII
    with open(path, encoding="utf-8", errors="replace") as f:
        toks = []
        for line in f:
            toks.extend(line.split())
    if not toks:
        return np.zeros((0, 3)), np.zeros((0, 3), dtype=np.int64)
    k = 0
    npnt = int(toks[k]); k += 1
    need = 4 * npnt
    vals = np.asarray([float(x) for x in toks[k:k + need]], dtype=np.float64)
    k += need
    pnt = vals.reshape((4, npnt)).T
    vertices = pnt[:, 1:4]
    faces = np.zeros((0, 3), dtype=np.int64)
    if k < len(toks):
        ndhk = int(toks[k]); k += 1
        if ndhk > 0:
            need_i = 4 * ndhk
            ints = np.asarray([int(x) for x in toks[k:k + need_i]], dtype=np.int64)
            tri = ints.reshape((4, ndhk)).T[:, 1:4]
            faces = tri  # ASCII costuma já estar 1-based no export; mantemos e corrigimos abaixo
            # Heurística: se houver zeros, então é 0-based; senão assume 1-based.
            if faces.size and faces.min() >= 1:
                faces = faces - 1
    return vertices, faces


def _fig_ventricle_mesh_3d(plt, vertices: np.ndarray, faces: np.ndarray, title: str) -> Any:
    """Página A4 com 3 vistas 3D da malha (se disponível)."""
    fig = plt.figure(figsize=_a4_inches())
    fig.patch.set_facecolor("#ffffff")
    fig.suptitle(title, fontsize=14, fontweight="bold", y=0.97, color="#0f172a")
    if vertices.size == 0 or faces.size == 0:
        ax = fig.add_axes([0.06, 0.12, 0.88, 0.78])
        ax.axis("off")
        ax.text(0.5, 0.5, "Malha 3D não disponível (ventricle.tri ausente/inválido).", ha="center", fontsize=12, color="#64748b")
        return fig

    from mpl_toolkits.mplot3d import Axes3D  # noqa: F401

    views = [(20, -65, "Vista oblíqua"), (0, -90, "Vista frontal"), (90, -90, "Vista superior")]
    for i, (elev, azim, lbl) in enumerate(views):
        ax = fig.add_subplot(2, 2, i + 1, projection="3d")
        ax.plot_trisurf(
            vertices[:, 0],
            vertices[:, 1],
            vertices[:, 2],
            triangles=faces,
            color="#a5b4fc",
            edgecolor="none",
            alpha=0.95,
        )
        ax.view_init(elev=elev, azim=azim)
        ax.set_title(lbl, fontsize=10, color="#0f172a", pad=8)
        ax.set_axis_off()
    ax4 = fig.add_subplot(2, 2, 4)
    ax4.axis("off")
    ax4.text(
        0.02,
        0.98,
        "Nota",
        fontsize=11,
        fontweight="bold",
        color="#0f172a",
        va="top",
    )
    ax4.text(
        0.02,
        0.86,
        "Estas imagens vêm do ficheiro de geometria do ECGsim (formato MBF `.tri`).\n"
        "Se `model/ventricle.tri` não existir, o sistema tenta fallbacks (ex.: `heart.tri`).",
        fontsize=9.5,
        color="#334155",
        va="top",
    )
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    return fig


def _read_ecgsim_case_txt(root: str) -> str:
    path = os.path.join(root, "ecgsim_case_dir.txt")
    if not os.path.isfile(path):
        return ""
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                s = line.strip()
                if s and not s.startswith("#"):
                    return s
    except OSError:
        return ""
    return ""


def _load_run_params_json(root: str) -> dict[str, Any] | None:
    path = os.path.join(root, "analysis_export", "ecgsim_run_params.json")
    if not os.path.isfile(path):
        return None
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError):
        return None


def _resolve_case_dir(root: str, params: dict[str, Any] | None) -> str | None:
    case = ""
    if params:
        case = (params.get("case_dir_resolved") or "").strip()
        if not case:
            case = (params.get("ECGSIM_CASE_DIR") or "").strip()
    if not case:
        case = _read_ecgsim_case_txt(root).strip()
    if not case:
        return None
    import srcpreprocess as pre

    return pre.try_resolve_ecgsim_case_dir(case)


def _scan_ecgsim_export_lines(case_resolved: str) -> list[str]:
    lines: list[str] = [
        "=== Inventário do export ECGsim (pasta resolvida) ===",
        case_resolved,
        "",
    ]
    ecgs = os.path.join(case_resolved, "ecgs")
    vb = os.path.join(case_resolved, "ventricular_beats", "beat1", "user.source")
    md = os.path.join(case_resolved, "model")
    if os.path.isdir(ecgs):
        refecgs = sorted(glob.glob(os.path.join(ecgs, "*.refECG")))
        lines.append(f"• ecgs/*.refECG: {len(refecgs)} ficheiro(s)")
        for p in refecgs[:25]:
            try:
                sz = os.path.getsize(p)
            except OSError:
                sz = -1
            lines.append(f"    – {os.path.basename(p)}  ({sz} bytes)")
        if len(refecgs) > 25:
            lines.append(f"    … (+{len(refecgs) - 25} mais)")
        others = sorted(
            f for f in os.listdir(ecgs) if f.lower().endswith((".csv", ".txt", ".dat"))
        )
        if others:
            lines.append(f"• Outros em ecgs/ (amostra): {', '.join(others[:20])}")
    else:
        lines.append("• (pasta ecgs/ não encontrada)")
    lines.append("")
    if os.path.isfile(vb):
        try:
            lines.append(f"• ventricular_beats/beat1/user.source: {os.path.getsize(vb)} bytes")
        except OSError:
            lines.append("• ventricular_beats/beat1/user.source: (erro ao ler tamanho)")
    else:
        lines.append("• user.source: não encontrado")
    lines.append("")
    if os.path.isdir(md):
        try:
            mfiles = sorted(os.listdir(md))
            lines.append(f"• model/: {len(mfiles)} entrada(s)")
            for name in mfiles[:20]:
                lines.append(f"    – {name}")
            if len(mfiles) > 20:
                lines.append(f"    … (+{len(mfiles) - 20} mais)")
        except OSError as exc:
            lines.append(f"• model/: erro ao listar ({exc})")
    else:
        lines.append("• model/: não encontrada")
    return lines


def _count_csv_dir(d: str) -> int:
    if not os.path.isdir(d):
        return 0
    try:
        return sum(1 for f in os.listdir(d) if f.lower().endswith(".csv"))
    except OSError:
        return 0


def _format_run_params_lines(params: dict[str, Any]) -> list[str]:
    out = ["=== Metadados (analysis_export/ecgsim_run_params.json) ===", ""]
    for k in sorted(params.keys()):
        v = params[k]
        if k == "model_files_sample" and isinstance(v, list):
            out.append(f"{k}: ({len(v)} itens)")
            for x in v[:20]:
                out.append(f"    {x}")
            if len(v) > 20:
                out.append("    …")
            continue
        if isinstance(v, (dict, list)):
            s = json.dumps(v, ensure_ascii=False)
        else:
            s = str(v)
        if len(s) > 180:
            s = s[:177] + "…"
        out.append(f"{k}: {s}")
    return out


def _paginate_lines(lines: list[str], width: int, per_page: int) -> list[list[str]]:
    flat: list[str] = []
    for L in lines:
        if not (L or "").strip():
            flat.append("")
            continue
        wrapped = textwrap.wrap(L, width=width) or [L]
        flat.extend(wrapped)
    if not flat:
        return [[""]]
    pages: list[list[str]] = []
    buf: list[str] = []
    for L in flat:
        buf.append(L)
        if len(buf) >= per_page:
            pages.append(buf)
            buf = []
    if buf:
        pages.append(buf)
    return pages


def _save_text_pages(pdf, plt, title: str, lines: list[str]) -> None:
    chunks = _paginate_lines(lines, width=98, per_page=46)
    for i, chunk in enumerate(chunks):
        fig = plt.figure(figsize=(8.27, 11.69))
        fig.patch.set_facecolor("#ffffff")
        ttl = title if i == 0 else f"{title} (cont. {i + 1}/{len(chunks)})"
        fig.text(0.06, 0.95, ttl, fontsize=11, fontweight="bold", color="#0f172a", va="top")
        body = "\n".join(chunk)
        fig.text(
            0.06,
            0.90,
            body,
            fontsize=7.2,
            va="top",
            ha="left",
            family="monospace",
            color="#1e293b",
            wrap=False,
        )
        pdf.savefig(fig, bbox_inches="tight", facecolor="white")
        plt.close(fig)


def _aligned_mat_lines(root: str) -> list[str]:
    mat_path = os.path.join(root, "analysis_export", "ecgsim_aligned.mat")
    lines = ["=== Ficheiro MATLAB alinhado (ecgsim_aligned.mat) ===", ""]
    if not os.path.isfile(mat_path):
        lines.append("(ficheiro ausente — execute o MATLAB batch_export.m se precisar deste ramo.)")
        return lines
    try:
        from scipy.io import loadmat

        raw = loadmat(mat_path, squeeze_me=True, struct_as_record=False)
        lines.append(f"Caminho: {os.path.abspath(mat_path)}")
        lines.append(f"Tamanho: {os.path.getsize(mat_path)} bytes")
        for key in sorted(raw.keys()):
            if key.startswith("__"):
                continue
            val = raw[key]
            if hasattr(val, "shape"):
                lines.append(f"• {key}: shape={tuple(np.asarray(val).shape)}, dtype={np.asarray(val).dtype}")
            else:
                lines.append(f"• {key}: {type(val).__name__}")
        if "dt_s" in raw:
            lines.append(f"• dt_s (amostragem): {float(np.asarray(raw['dt_s']).ravel()[0]):.6g} s")
    except Exception as exc:
        lines.append(f"Erro ao ler .mat: {exc}")
    return lines


def _csv_preview_lines(root: str, rel: str, title: str, max_rows: int = 18) -> list[str] | None:
    path = os.path.join(root, rel)
    if not os.path.isfile(path):
        return None
    try:
        df = pd.read_csv(path)
    except Exception:
        return None
    lines = [title, f"(ficheiro: {rel}, {len(df)} linhas)", ""]
    sub = df.head(max_rows)
    lines.append(sub.to_string(index=False))
    if len(df) > max_rows:
        lines.append("")
        lines.append(f"… ({len(df) - max_rows} linhas omitidas)")
    return lines


def _compute_activation_summary(proc_dir: str, detect_activation):
    """Replica a lógica do dashboard: tempo de ativação por CSV processado."""
    rows: list[dict[str, Any]] = []
    failed: list[str] = []
    if not os.path.isdir(proc_dir):
        return pd.DataFrame(), failed
    paths = sorted(glob.glob(os.path.join(proc_dir, "*.csv")))
    for path in paths:
        fn = os.path.basename(path)
        try:
            data = pd.read_csv(path)
            t = np.asarray(data["tempo"].values, dtype=np.float64)
            s = np.asarray(data["sinal"].values, dtype=np.float64)
            t_act, _, _ = detect_activation(t, s, benchmark=False)
            rows.append(
                {
                    "arquivo": fn,
                    "tempo_ativacao_s": float(t_act),
                    "n_amostras": int(t.size),
                    "t_ini_s": float(t[0]) if t.size else float("nan"),
                    "t_fim_s": float(t[-1]) if t.size else float("nan"),
                }
            )
        except Exception:
            failed.append(fn)
    return pd.DataFrame(rows), failed


def _fig_df_barchart(plt, df: pd.DataFrame) -> Any:
    if df.empty:
        fig, ax = plt.subplots(figsize=(8.27, 4.0))
        ax.axis("off")
        ax.text(0.5, 0.55, "Sem CSV em data_processed/", ha="center", fontsize=11, color="#64748b")
        ax.text(
            0.5,
            0.35,
            "Execute main.py após colocar dados em data_raw/.",
            ha="center",
            fontsize=9,
            color="#94a3b8",
        )
        return fig
    fig, (ax0, ax1) = plt.subplots(
        2,
        1,
        figsize=(8.27, 10.5),
        gridspec_kw={"height_ratios": [1.2, 1.0]},
    )
    ax0.axis("off")
    ax0.set_title("Tempos de ativação (detect_activation)", fontsize=11, color="#0f172a", pad=8)
    show = df.head(35).copy()
    tbl = ax0.table(
        cellText=show.astype(str).values.tolist(),
        colLabels=list(show.columns),
        loc="center",
        cellLoc="center",
    )
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(6)
    tbl.scale(1.0, 1.35)
    names = [str(a)[:32] for a in df["arquivo"]]
    ax1.barh(names, df["tempo_ativacao_s"], color="#6366f1", edgecolor="#312e81", linewidth=0.3)
    ax1.set_xlabel("t_ativação (s)")
    ax1.grid(True, axis="x", alpha=0.35)
    ax1.invert_yaxis()
    fig.subplots_adjust(left=0.28, right=0.97, top=0.94, bottom=0.06, hspace=0.22)
    return fig


def _fig_signal_pair(
    plt,
    file_path: str,
    pre,
    detect_activation,
    activation_t_window: tuple[float, float],
) -> Any:
    data = pd.read_csv(file_path)
    t = np.asarray(data["tempo"].values, dtype=np.float64)
    s = np.asarray(data["sinal"].values, dtype=np.float64)
    t_act, ds, t_plot = detect_activation(t, s, benchmark=False)
    # Alinha o sinal à janela temporal efetiva usada pela detecção para
    # garantir x/y com o mesmo tamanho no gráfico do laudo.
    t_norm, _ = pre.normalize_series_time_seconds(t)
    t0, t1 = activation_t_window
    mask = (t_norm >= float(t0)) & (t_norm <= float(t1))
    s_plot = s[mask]
    if s_plot.shape[0] != t_plot.shape[0]:
        n = min(int(t_plot.shape[0]), int(s.shape[0]))
        t_plot = t_plot[:n]
        s_plot = s[:n]
    ds_np = np.asarray(pre.to_numpy(ds))
    if ds_np.shape[0] != t_plot.shape[0]:
        ds_np = ds_np[: int(t_plot.shape[0])]
    fig, (ax0, ax1) = plt.subplots(2, 1, figsize=(8.27, 9.2), sharex=True)
    ax0.plot(t_plot, s_plot, color="#2563eb", lw=0.75)
    ax0.axvline(t_act, color="#dc2626", ls="--", lw=1.0, label=f"t_act={t_act:.6f} s")
    ax0.set_ylabel("Sinal")
    ax0.set_title(os.path.basename(file_path), fontsize=9, color="#0f172a")
    ax0.legend(loc="upper right", fontsize=7)
    ax0.grid(True, alpha=0.28)
    ax1.plot(t_plot, ds_np, color="#059669", lw=0.75)
    ax1.axvline(t_act, color="#dc2626", ls="--", lw=1.0)
    ax1.set_xlabel("Tempo (s)")
    ax1.set_ylabel("ds/dt")
    ax1.grid(True, alpha=0.28)
    fig.align_ylabels([ax0, ax1])
    fig.subplots_adjust(hspace=0.14, top=0.93, bottom=0.07, left=0.09, right=0.97)
    return fig


def _fig_dashboard_summary(plt, summary_df: pd.DataFrame) -> Any:
    """Replica os cartões do dashboard com métricas agregadas."""
    fig = plt.figure(figsize=(8.27, 4.6))
    fig.patch.set_facecolor("#ffffff")
    ax = fig.add_axes([0, 0, 1, 1])
    ax.axis("off")
    ax.text(0.04, 0.95, "Resumo quantitativo (estado exportado da dashboard)", fontsize=12, fontweight="bold", color="#0f172a", va="top")
    n_ok = int(len(summary_df))
    if n_ok <= 0:
        ax.text(0.04, 0.78, "Sem sinais válidos para estatísticas.", fontsize=11, color="#64748b")
        return fig

    vals = summary_df["tempo_ativacao_s"].to_numpy(dtype=np.float64)
    metrics = [
        ("Total de sinais analisados", f"{n_ok}"),
        ("Tempo médio de ativação", f"{float(np.mean(vals)):.6f} s"),
        ("Tempo mínimo", f"{float(np.min(vals)):.6f} s"),
        ("Tempo máximo", f"{float(np.max(vals)):.6f} s"),
        ("Mediana", f"{float(np.median(vals)):.6f} s"),
        ("Outliers", f"{int(np.sum(summary_df['is_outlier']))}"),
        ("Desvio padrão", f"{float(np.std(vals)):.6f} s"),
        ("p95", f"{float(np.percentile(vals, 95)):.6f} s"),
        ("IQR", f"{float(np.percentile(vals, 75) - np.percentile(vals, 25)):.6f} s"),
    ]
    xs = [0.04, 0.36, 0.68]
    ys = [0.78, 0.58, 0.38]
    idx = 0
    for y in ys:
        for x in xs:
            if idx >= len(metrics):
                break
            k, v = metrics[idx]
            ax.add_patch(plt.Rectangle((x, y - 0.13), 0.28, 0.16, facecolor="#f8fafc", edgecolor="#cbd5e1", linewidth=0.8))
            ax.text(x + 0.01, y + 0.005, k, fontsize=8.5, color="#475569", va="top")
            ax.text(x + 0.01, y - 0.055, v, fontsize=11, color="#0f172a", va="top", fontweight="bold")
            idx += 1
    return fig


def _fig_activation_hist_pdf(plt, df: pd.DataFrame) -> Any:
    fig, ax = plt.subplots(figsize=(8.27, 4.6))
    if df.empty:
        ax.axis("off")
        ax.text(0.5, 0.55, "Sem dados para histograma", ha="center", fontsize=11, color="#64748b")
        return fig
    vals = df["tempo_ativacao_s"].to_numpy(dtype=np.float64)
    nbins = max(5, min(30, int(max(1, round(len(vals) ** 0.5) * 2))))
    ax.hist(vals, bins=nbins, color="#38bdf8", edgecolor="#0369a1", alpha=0.9)
    ax.set_title("Distribuição dos tempos de ativação", fontsize=11, color="#0f172a")
    ax.set_xlabel("Tempo de ativação (s)")
    ax.set_ylabel("Contagem")
    ax.grid(True, axis="y", alpha=0.25)
    fig.tight_layout()
    return fig


def _fig_activation_bars_pdf(plt, df: pd.DataFrame) -> Any:
    fig, ax = plt.subplots(figsize=(8.27, 4.9))
    if df.empty:
        ax.axis("off")
        ax.text(0.5, 0.55, "Sem dados para comparação", ha="center", fontsize=11, color="#64748b")
        return fig
    show = df.copy()
    show = show.sort_values("tempo_ativacao_s", ascending=True)
    colors = np.where(show.get("is_outlier", False), "#fb7185", "#818cf8")
    labels = [str(x)[:36] for x in show["arquivo"].tolist()]
    ax.bar(labels, show["tempo_ativacao_s"].to_numpy(dtype=np.float64), color=colors, edgecolor="#3730a3", linewidth=0.35)
    ax.set_title("Comparação de tempos de ativação", fontsize=11, color="#0f172a")
    ax.set_xlabel("Ficheiro")
    ax.set_ylabel("Tempo de ativação (s)")
    ax.tick_params(axis="x", rotation=42, labelsize=7)
    ax.grid(True, axis="y", alpha=0.25)
    fig.tight_layout()
    return fig


def _append_runtime_and_plots(pdf, plt, mpimg, root: str) -> None:
    """Metadados, inventário ECGsim, tabelas, PNGs de análise e gráficos a partir dos CSV."""
    import srcpreprocess as pre

    pre.configure_backend()
    from srcanalysis import (
        DEFAULT_ACTIVATION_T_WINDOW,
        compare_activation_methods,
        detect_activation,
        robust_outlier_mask,
        summarize_activation_deltas,
    )

    proc_dir = os.path.join(root, "data_processed")
    raw_dir = os.path.join(root, "data_raw")
    plot_dir = os.path.join(root, "analysis_export", "plots")
    pngs = sorted(glob.glob(os.path.join(plot_dir, "*.png"))) if os.path.isdir(plot_dir) else []

    head_lines = [
        "=== Resumo de pastas do projeto ===",
        "",
        f"• data_raw: {_count_csv_dir(raw_dir)} ficheiro(s) .csv",
        f"• data_processed: {_count_csv_dir(proc_dir)} ficheiro(s) .csv",
        f"• analysis_export/plots: {len(pngs)} ficheiro(s) .png",
    ]
    head_lines.append("")
    _save_text_pages(pdf, plt, "Dados do projeto e pastas", head_lines)

    params = _load_run_params_json(root)
    if params:
        _save_text_pages(pdf, plt, "Metadados sincronizados", _format_run_params_lines(params))
    else:
        _save_text_pages(
            pdf,
            plt,
            "Metadados sincronizados",
            ["(ecgsim_run_params.json não encontrado — execute: python run.py workflow sync)", ""],
        )

    resolved = _resolve_case_dir(root, params)
    if resolved:
        try:
            inv_lines = _scan_ecgsim_export_lines(resolved)
        except Exception as exc:
            inv_lines = ["=== Inventário do export ECGsim ===", "", f"Erro: {exc}"]
        _save_text_pages(pdf, plt, "Export ECGsim (ficheiros gerados pelo simulador)", inv_lines)
    else:
        _save_text_pages(
            pdf,
            plt,
            "Export ECGsim (ficheiros gerados pelo simulador)",
            [
                "(Nenhuma pasta de caso resolvida — defina ECGSIM_CASE_DIR, ecgsim_case_dir.txt",
                " ou guarde o caminho no dashboard.)",
                "",
            ],
        )

    _save_text_pages(pdf, plt, "MATLAB alinhado", _aligned_mat_lines(root))

    for rel, page_title in (
        ("analysis_export/sensitivity_fc_vs_t_ativ.csv", "Tabela: sensitivity_fc_vs_t_ativ"),
        ("analysis_export/sweep_delta_t.csv", "Tabela: sweep_delta_t"),
    ):
        block = _csv_preview_lines(
            root,
            rel,
            f"=== {os.path.basename(rel)} ===",
        )
        if block:
            _save_text_pages(pdf, plt, page_title, block)

    sum_df, failed = _compute_activation_summary(proc_dir, detect_activation)
    if failed:
        fail_txt = "\n".join(
            ["=== Ficheiros excluídos do cálculo (erro ao ler/analisar) ===", ""]
            + [f"• {f}" for f in failed]
        )
        _save_text_pages(pdf, plt, "Avisos — análise", fail_txt.split("\n"))

    if not sum_df.empty:
        vals = sum_df["tempo_ativacao_s"].to_numpy(dtype=np.float64)
        out_mask = robust_outlier_mask(vals) | ((vals < 0.0) | (vals > 0.15))
        sum_df["is_outlier"] = out_mask
        stats_lines = [
            "=== Estatísticas agregadas (tempo de ativação) ===",
            "",
            f"Total de sinais válidos: {len(sum_df)}",
            f"Média: {float(np.mean(vals)):.6f} s",
            f"Mediana: {float(np.median(vals)):.6f} s",
            f"Desvio padrão: {float(np.std(vals)):.6f} s",
            f"Mínimo: {float(np.min(vals)):.6f} s",
            f"Máximo: {float(np.max(vals)):.6f} s",
            f"p95: {float(np.percentile(vals, 95)):.6f} s",
            f"IQR: {float(np.percentile(vals, 75) - np.percentile(vals, 25)):.6f} s",
            f"Outliers detectados: {int(np.sum(out_mask))}",
        ]
        _save_text_pages(pdf, plt, "Resumo estatístico", stats_lines)

        cmp_rows: list[dict[str, Any]] = []
        for path in sorted(glob.glob(os.path.join(proc_dir, "*.csv"))):
            try:
                data = pd.read_csv(path)
                t = np.asarray(data["tempo"].values, dtype=np.float64)
                s = np.asarray(data["sinal"].values, dtype=np.float64)
                cmp = compare_activation_methods(t, s)
                cmp_rows.append(
                    {
                        "arquivo": os.path.basename(path),
                        "t_base_s": cmp["t_base_s"],
                        "t_compare_s": cmp["t_compare_s"],
                        "delta_t_abs_s": cmp["delta_t_abs_s"],
                    }
                )
            except Exception:
                continue
        if cmp_rows:
            cmp_df = pd.DataFrame(cmp_rows).sort_values("delta_t_abs_s", ascending=False)
            cmp_stats = summarize_activation_deltas(cmp_df["delta_t_abs_s"].to_numpy(dtype=np.float64))
            cmp_lines = [
                "=== Concordância de métodos (baseline vs controlo) ===",
                "",
                "Baseline: ecg_argmax_abs_ddt",
                "Controlo: ecg_argmin_ddt",
                f"Média |Δt|: {cmp_stats['mean_abs_s']:.6f} s",
                f"p95 |Δt|: {cmp_stats['p95_abs_s']:.6f} s",
                f"Máximo |Δt|: {cmp_stats['max_abs_s']:.6f} s",
                "",
                "Top sinais por |Δt|:",
            ]
            for _, row in cmp_df.head(15).iterrows():
                cmp_lines.append(
                    f"- {row['arquivo']}: baseline={row['t_base_s']:.6f} s, "
                    f"controlo={row['t_compare_s']:.6f} s, |Δt|={row['delta_t_abs_s']:.6f} s"
                )
            _save_text_pages(pdf, plt, "Concordância entre métodos", cmp_lines)

    fig_tab = _fig_df_barchart(plt, sum_df)
    fig_tab.suptitle("Cálculos: tempos de ativação por ficheiro processado", fontsize=12, y=0.995)
    pdf.savefig(fig_tab, bbox_inches="tight", facecolor="white")
    plt.close(fig_tab)

    max_inline = 8
    paths_proc = sorted(glob.glob(os.path.join(proc_dir, "*.csv")))[:max_inline]
    for path in paths_proc:
        try:
            fig_s = _fig_signal_pair(
                plt,
                path,
                pre,
                detect_activation,
                DEFAULT_ACTIVATION_T_WINDOW,
            )
            fig_s.suptitle(
                f"Sinal e derivada (laudo) — {os.path.basename(path)}",
                fontsize=11,
                y=0.995,
            )
            pdf.savefig(fig_s, bbox_inches="tight", facecolor="white")
            plt.close(fig_s)
        except Exception as exc:
            fig_e, ax_e = plt.subplots(figsize=(8.27, 3.0))
            ax_e.axis("off")
            ax_e.text(0.5, 0.5, f"Erro ao plotar {os.path.basename(path)}:\n{exc}", ha="center", fontsize=9)
            pdf.savefig(fig_e, bbox_inches="tight", facecolor="white")
            plt.close(fig_e)

    max_png_pages = 14
    chunk = 2
    for i in range(0, min(len(pngs), max_png_pages * chunk), chunk):
        batch = pngs[i : i + chunk]
        fig = plt.figure(figsize=(8.27, 11.69))
        fig.suptitle(
            "Gráficos guardados pelo pipeline (analysis_export/plots)",
            fontsize=11,
            y=0.98,
            color="#0f172a",
        )
        n = len(batch)
        for j, pth in enumerate(batch):
            ax = fig.add_subplot(1, n, j + 1)
            try:
                img = mpimg.imread(pth)
                ax.imshow(img)
            except Exception as exc:
                ax.text(0.5, 0.5, f"Erro ao ler\n{os.path.basename(pth)}\n{exc}", ha="center", fontsize=7)
            ax.set_title(os.path.basename(pth)[:48], fontsize=7)
            ax.axis("off")
        plt.subplots_adjust(left=0.02, right=0.98, top=0.92, bottom=0.02, wspace=0.06)
        pdf.savefig(fig, bbox_inches="tight", facecolor="white")
        plt.close(fig)
    if len(pngs) > max_png_pages * chunk:
        tail = len(pngs) - max_png_pages * chunk
        fig = plt.figure(figsize=(8.27, 2.5))
        fig.text(0.5, 0.5, f"(+{tail} PNGs não incluídos no PDF — ver pasta analysis_export/plots/)", ha="center")
        pdf.savefig(fig, bbox_inches="tight", facecolor="white")
        plt.close(fig)


def _append_dashboard_snapshot(
    pdf,
    plt,
    root: str,
    *,
    proc_dir_override: str | None = None,
    selected_file: str | None = None,
    name_filter: str = "",
    only_outliers: bool = False,
) -> None:
    """Exporta para PDF o mesmo recorte de dados visível na dashboard."""
    from srcanalysis import _ds_to_numpy, detect_activation, robust_outlier_mask

    if proc_dir_override:
        proc_dir = os.path.abspath(os.path.expanduser(proc_dir_override))
    else:
        proc_dir = os.path.join(root, "data_processed")
    if not os.path.isdir(proc_dir):
        return

    paths = sorted(glob.glob(os.path.join(proc_dir, "*.csv")))
    rows: list[dict[str, Any]] = []
    for path in paths:
        try:
            data = pd.read_csv(path)
            t = data["tempo"].values
            s = data["sinal"].values
            t_act, _, _ = detect_activation(t, s, benchmark=False)
            rows.append({"arquivo": os.path.basename(path), "tempo_ativacao_s": float(t_act), "_path": path})
        except Exception:
            continue
    if not rows:
        return
    summary_df = pd.DataFrame(rows).sort_values("tempo_ativacao_s", ascending=True).reset_index(drop=True)
    vals = summary_df["tempo_ativacao_s"].to_numpy(dtype=np.float64)
    summary_df["is_outlier"] = robust_outlier_mask(vals) | ((vals < 0.0) | (vals > 0.15))

    view_df = summary_df.copy()
    nf = (name_filter or "").strip().lower()
    if nf:
        view_df = view_df[view_df["arquivo"].str.lower().str.contains(nf, na=False)]
    if bool(only_outliers):
        view_df = view_df[view_df["is_outlier"]]
    if view_df.empty:
        view_df = summary_df.copy()

    fig_summary = _fig_dashboard_summary(plt, summary_df)
    pdf.savefig(fig_summary, bbox_inches="tight", facecolor="white")
    plt.close(fig_summary)

    chosen_path = ""
    if selected_file:
        selected_name = os.path.basename(str(selected_file))
        m = summary_df[summary_df["arquivo"] == selected_name]
        if not m.empty:
            chosen_path = str(m.iloc[0]["_path"])
    if not chosen_path:
        chosen_path = str(view_df.iloc[0]["_path"])

    try:
        data = pd.read_csv(chosen_path)
        t = np.asarray(data["tempo"].values, dtype=np.float64)
        s = np.asarray(data["sinal"].values, dtype=np.float64)
        t_act, ds, t_used = detect_activation(t, s, benchmark=False)
        ds_np = _ds_to_numpy(ds)
        n = min(len(t_used), len(s), len(ds_np))
        fig_sig, (ax0, ax1) = plt.subplots(2, 1, figsize=(8.27, 8.6), sharex=True)
        ax0.plot(t_used[:n], s[:n], color="#60a5fa", lw=1.1, label="Sinal")
        ax0.axvline(float(t_act), color="#f472b6", lw=1.2, ls="--", label=f"t_ativ={float(t_act):.6f} s")
        ax0.set_ylabel("Amplitude")
        ax0.set_title(f"Visualização do sinal — {os.path.basename(chosen_path)}", fontsize=10)
        ax0.grid(True, alpha=0.25)
        ax0.legend(loc="upper right", fontsize=8)
        ax1.plot(t_used[:n], ds_np[:n], color="#a78bfa", lw=1.0, label="Derivada")
        ax1.axvline(float(t_act), color="#f472b6", lw=1.2, ls="--")
        ax1.set_xlabel("Tempo (s)")
        ax1.set_ylabel("d/dt")
        ax1.grid(True, alpha=0.25)
        ax1.legend(loc="upper right", fontsize=8)
        fig_sig.tight_layout()
        pdf.savefig(fig_sig, bbox_inches="tight", facecolor="white")
        plt.close(fig_sig)
    except Exception:
        pass

    fig_bar = _fig_activation_bars_pdf(plt, view_df)
    pdf.savefig(fig_bar, bbox_inches="tight", facecolor="white")
    plt.close(fig_bar)

    fig_hist = _fig_activation_hist_pdf(plt, view_df)
    pdf.savefig(fig_hist, bbox_inches="tight", facecolor="white")
    plt.close(fig_hist)


def build_pdf(
    path_out: str,
    *,
    proc_dir_override: str | None = None,
    selected_file: str | None = None,
    name_filter: str = "",
    only_outliers: bool = False,
) -> str:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.image as mpimg
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages

    root = _project_root()
    os.makedirs(os.path.dirname(os.path.abspath(path_out)) or ".", exist_ok=True)
    gen = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    col_origem = """ORIGEM E INTEGRAÇÃO
• ECGsim 3.0.1: export mínimo do caso (model/, ecgs/, ventricular_beats/beat1/user.source, ecgs/*.refECG; ventricle.tri opcional para malha MBF). Pode-se indicar uma pasta invólucro com um único caso válido por baixo; o Python normaliza o caminho. O simulador em si não corre no pipeline.
• data_raw/*.csv: colunas tempo e sinal (export MATLAB ou outros).
• ecgs/*.refECG → refecg_io.py (main.py / ecgsim_workflow refecg-sync) → data_raw/refecg_*.csv (tempo,sinal por derivação).
• run.py workflow digitize: etapa opcional; cliques sobre imagem → CSV em data_raw.
• MATLAB: export_ecgsim_aligned.m → analysis_export/ecgsim_aligned.mat.
• main.py: valida CSVs, batch_preprocess, batch_analysis, run_dashboard."""

    col_proc = """PROCESSAMENTO DE SINAL
• Pré-processamento (preprocess_signal / batch_preprocess):
  1) Leitura CSV (pandas).
  2) normalize_series_time_seconds (segundos; conversão ms→s se aplicável).
  3) Remoção de tendência: s -= mean(s) (CPU).
  4) Butterworth passa-banda 4ª ordem + filtfilt (SciPy; ~5–ECGSIM_LOWPASS_HZ Hz, CPU).
  5) Normalização vetorial por pico absoluto (s_norm = s/ max(|s|); fallback se pico=0).
     Motor configurável: ECGSIM_VECTOR_ENGINE = auto|torch|cupy|numpy.
  6) Saída: data_processed/*_proc.csv (tempo, sinal).
• Análise (detect_activation / batch_analysis):
  Janela por defeito 20–120 ms (QRS); suavização Savitzky-Golay; derivada np.gradient(s,t);
  instante por inclinação negativa máxima (argmin ds/dt) com fallback robusto para |ds/dt| máx.
  em sinais de baixa qualidade; aviso fisiológico; gráficos em analysis_export/plots (ou interativo com ECGSIM_INTERACTIVE_ANALYSIS=1).
• analysis_pa_ecg.py: alinha TMP e ECG do .mat com _preprocess_like_main (mesmo filtro e norm CPU) e detect_activation / sensibilidade."""

    with PdfPages(path_out) as pdf:
        # Capa (relatório ECG em A4) + faixa de sinal do ficheiro selecionado (se possível)
        params = _load_run_params_json(root)
        case_resolved = _resolve_case_dir(root, params)
        lead_label = os.path.basename(str(selected_file)) if selected_file else ""
        t_cover = None
        s_cover = None
        if proc_dir_override:
            _proc = os.path.abspath(os.path.expanduser(proc_dir_override))
        else:
            _proc = os.path.join(root, "data_processed")
        if selected_file:
            cand = os.path.join(_proc, os.path.basename(str(selected_file)))
            if os.path.isfile(cand):
                try:
                    dfc = pd.read_csv(cand)
                    t_cover = np.asarray(dfc["tempo"].values, dtype=np.float64)
                    s_cover = np.asarray(dfc["sinal"].values, dtype=np.float64)
                except Exception:
                    t_cover = None
                    s_cover = None
        fig = _fig_ecg_report_cover(
            plt,
            title="RELATÓRIO DE ECG",
            generated_utc=gen,
            project_root=root,
            case_dir=case_resolved,
            lead_label=lead_label,
            t=t_cover,
            s=s_cover,
        )
        pdf.savefig(fig, bbox_inches="tight", facecolor="white")
        plt.close(fig)

        # Página 3D — malha ventricular do ECGsim (se disponível)
        try:
            import srcventricle_tri as vtri

            if case_resolved:
                mesh = vtri.resolve_valid_ventricle_tri_mesh(case_resolved)
            else:
                mesh = None
            if mesh:
                tri_path, summary = mesh
                verts, faces = _load_mbf_tri(tri_path)
                fig3d = _fig_ventricle_mesh_3d(
                    plt,
                    verts,
                    faces,
                    title=f"Geometria 3D ventricular (ECGsim) — {os.path.basename(tri_path)} | npnt={summary.get('npnt')}",
                )
                pdf.savefig(fig3d, bbox_inches="tight", facecolor="white")
                plt.close(fig3d)
        except Exception:
            pass

        # Página tabela lado a lado (duas colunas de texto)
        fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(8.27, 11.69))
        for ax in (ax_l, ax_r):
            ax.axis("off")
        fig.suptitle(
            "Visão lado a lado: origem vs processamento",
            fontsize=12,
            fontweight="bold",
            color="#0f172a",
            y=0.97,
        )
        ax_l.text(
            0.02,
            0.96,
            _para(col_origem.split("\n")),
            transform=ax_l.transAxes,
            fontsize=8.5,
            va="top",
            ha="left",
            family="sans-serif",
            color="#1e293b",
        )
        ax_r.text(
            0.02,
            0.96,
            _para(col_proc.split("\n")),
            transform=ax_r.transAxes,
            fontsize=8.5,
            va="top",
            ha="left",
            family="sans-serif",
            color="#1e293b",
        )
        ax_l.set_title("Coluna esquerda — origem", fontsize=9, color="#4338ca", loc="left", pad=12)
        ax_r.set_title("Coluna direita — processamento", fontsize=9, color="#166534", loc="left", pad=12)
        plt.subplots_adjust(left=0.06, right=0.97, top=0.92, bottom=0.04, wspace=0.08)
        pdf.savefig(fig, bbox_inches="tight", facecolor="white")
        plt.close(fig)

        # Diagrama esquemático
        fig = plt.figure(figsize=(8.27, 11.69))
        _draw_flowchart_page(fig)
        fig.suptitle("Diagrama esquemático do fluxo", fontsize=12, fontweight="bold", y=0.98, color="#0f172a")
        pdf.savefig(fig, bbox_inches="tight", facecolor="#f8fafc")
        plt.close(fig)

        _append_dashboard_snapshot(
            pdf,
            plt,
            root,
            proc_dir_override=proc_dir_override,
            selected_file=selected_file,
            name_filter=name_filter,
            only_outliers=only_outliers,
        )
        _append_runtime_and_plots(pdf, plt, mpimg, root)

    return os.path.abspath(path_out)


def main() -> int:
    root = _project_root()
    default_out = os.path.join(root, "analysis_export", "ecgsim_pipeline_layout.pdf")
    p = argparse.ArgumentParser(description="Exporta layout do pipeline ECGsim para PDF.")
    p.add_argument(
        "--out",
        "-o",
        default=default_out,
        help=f"Caminho do PDF (default: {default_out})",
    )
    args = p.parse_args()
    out = os.path.abspath(os.path.expanduser(args.out.strip()))
    try:
        path = build_pdf(out)
    except Exception as exc:
        print(f"[ECGsim] Erro ao gerar PDF: {exc}", file=sys.stderr)
        return 1
    print(f"[ECGsim] PDF gravado: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
