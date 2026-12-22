"""
Dashboard Streamlit para resultados em data_processed/ (CSV tempo, sinal).

Modo recomendado: streamlit run src/dashboard.py (cwd = raiz do repositório)
Desde main.py: run_dashboard(PROC_DIR) lança o servidor Streamlit num subprocesso.
"""

from __future__ import annotations

import html
import io
import json
import logging
import os
import warnings
from datetime import datetime, timezone

# Importante antes de `import streamlit`: evita ruído em modo bare (ex.: main.py
# importa este módulo só para run_dashboard em subprocesso).
for _ecgsim_log in (
    "streamlit.runtime.caching.cache_data_api",
    "streamlit.runtime.scriptrunner_utils.script_run_context",
):
    logging.getLogger(_ecgsim_log).setLevel(logging.ERROR)
import subprocess
import sys
from typing import List, Tuple

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

import case_manager as case_mgr
import deep_analysis as dana
import ecgsim_import as eimp
import srcpreprocess as pre
import srcventricle_tri as vtri
import teaching_explanations as teach_x
from srcanalysis import (
    _ds_to_numpy,
    compare_activation_methods,
    detect_activation,
    robust_outlier_mask,
    summarize_activation_deltas,
)

PROC_DIR = "data_processed"
_RAW_DIR = "data_raw"
_ENV_PROC = "ECGSIM_PROC_DIR"
# Pasta com ficheiros CSV (`tempo`, `sinal`) só para o dashboard — sem prioridade sobre ECGSIM_PROC_DIR.
_ENV_DATA_CSV_DIR = "ECGSIM_DATA_CSV_DIR"
_PARAMS_JSON = os.path.join("analysis_export", "ecgsim_run_params.json")
_SETUP_LOG = os.path.join("analysis_export", "ecgsim_setup.log")
_CASE_DIR_TXT = "ecgsim_case_dir.txt"

# Paleta sobre fundo escuro (dashboards de saúde / monitorização)
COLOR_SIGNAL = "#60a5fa"
COLOR_DERIV = "#a78bfa"
COLOR_VLINE = "#f472b6"
COLOR_BARS = "#818cf8"
COLOR_HIST = "#38bdf8"
COLOR_BARS_LINE = "rgba(129,140,248,0.4)"
PLOT_TEMPLATE = "plotly_dark"
CHART_PLOT_BG = "#131a2a"
CHART_GRID = "rgba(148,163,184,0.14)"
CHART_FONT = "#e2e8f0"
CHART_MUTED = "#94a3b8"


def _dashboard_project_dir() -> str:
    from ecgsim_paths import repo_root_str

    return repo_root_str()


def get_proc_dir() -> str:
    """
    Diretório dos CSV usados no resumo quantitativo e na visualização do sinal.

    Prioridade:
    1. ``ECGSIM_PROC_DIR`` — definido pelo ``main.py`` ao abrir o Streamlit (normalmente
       ``.../data_processed`` no projeto).
    2. ``ECGSIM_DATA_CSV_DIR`` — pasta absoluta com CSV explicitamente indicada (env).
    3. No Streamlit: campo opcional «Pasta com CSV…» (session state) se for pasta válida.
    4. Radio brutal vs pós-processados no projeto: ``data_raw`` ou ``data_processed``.
    5. Por defeito: ``data_processed`` na raiz do repositório.

    Nota: o caminho do export ECGsim (``ECGSIM_CASE_DIR`` / ``ecgsim_case_dir.txt``) não
    contém diretamente estes CSV; o pipeline gera-os em ``data_raw`` / ``data_processed``.
    """
    env_proc = os.environ.get(_ENV_PROC, "").strip()
    if env_proc:
        return os.path.abspath(env_proc)
    env_csv = os.environ.get(_ENV_DATA_CSV_DIR, "").strip()
    if env_csv:
        p = os.path.abspath(os.path.expanduser(env_csv))
        if os.path.isdir(p):
            return p
    root = _dashboard_project_dir()
    if _running_inside_streamlit():
        try:
            ov = (st.session_state.get("ECGSIM_DATA_CSV_OVERRIDE") or "").strip()
            if ov:
                p = os.path.abspath(os.path.expanduser(ov))
                if os.path.isdir(p):
                    return p
            if st.session_state.get("ECGSIM_DATA_SOURCE", "processed") == "raw":
                return os.path.abspath(os.path.join(root, _RAW_DIR))
        except Exception:
            pass
    return os.path.abspath(os.path.join(root, PROC_DIR))


def _load_ecgsim_run_params() -> dict | None:
    path = os.path.join(_dashboard_project_dir(), _PARAMS_JSON)
    if not os.path.isfile(path):
        return None
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError):
        return None


def _ecgsim_case_dir_txt_path() -> str:
    return os.path.join(_dashboard_project_dir(), _CASE_DIR_TXT)


def _read_saved_ecgsim_case_dir() -> str:
    """Primeira linha útil de ecgsim_case_dir.txt (comentários # ignorados)."""
    path = _ecgsim_case_dir_txt_path()
    if not os.path.isfile(path):
        return ""
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                s = line.strip()
                if s and not s.startswith("#"):
                    return s
    except OSError:
        return ""
    return ""


def _truncate_log_field(text: str, max_len: int) -> str:
    t = (text or "").replace("\n", " ").strip()
    if len(t) <= max_len:
        return t
    return t[: max_len - 3] + "..."


def _append_ecgsim_setup_log(event: str, **fields: str | int | bool) -> None:
    """Registo append-only (UTF-8) em analysis_export/ecgsim_setup.log."""
    root = _dashboard_project_dir()
    path = os.path.join(root, _SETUP_LOG)
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    parts = [f"{k}={v}" for k, v in fields.items()]
    line = f"[{ts}] {event}" + (f" | {' | '.join(parts)}" if parts else "") + "\n"
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(line)
    except OSError:
        pass


def _ventricle_status_message(project_root: str, export_root: str) -> str:
    """Resumo do export: critério mínimo ECGsim 3.x e estado opcional de ventricle.tri."""
    p = os.path.abspath(export_root)
    if not vtri.case_dir_has_minimal_ecgsim3_export(p):
        return (
            "Falta export mínimo ECGsim 3.x: pastas model/ e ecgs/, ficheiro "
            "ventricular_beats/beat1/user.source e pelo menos um ecgs/*.refECG."
        )
    canon = vtri.canonical_ventricle_tri_path(p)
    if os.path.isfile(canon):
        try:
            vtri.validate_mbf_tri_mesh(canon)
            return f"Export mínimo OK; model/ventricle.tri MBF válido: {canon}"
        except ValueError as exc:
            return (
                f"Aviso: existe model/ventricle.tri mas não é malha MBF válida (loadtri/ECGsim): {exc}"
            )
    resolved = vtri.resolve_valid_ventricle_tri_mesh(p)
    if resolved:
        alt_path, summary = resolved
        bn = os.path.basename(alt_path)
        return (
            f"Export mínimo OK; sem ventricle.tri — malha MBF válida em model/{bn} "
            f"(readECGsim/MATLAB e ECGSIM_VENTRICLE_TRI_FALLBACK). "
            f"modo={summary.get('mode')}, npnt={summary.get('npnt')}."
        )
    found = vtri.find_first_valid_ventricle_tri_outside_canonical(
        project_root, p, canon
    )
    if found:
        alt_path, alt_label, _ = found
        return (
            f"Export mínimo OK; malha ventricular opcional: cópia MBF em {alt_path!r} ({alt_label}). "
            f"Opcional: copiar para {canon}."
        )
    lines = vtri.format_searched_paths_lines(project_root, p)
    return (
        "Export mínimo OK; sem model/ventricle.tri — malha 3D/endocard por vértice não disponíveis. "
        "Caminhos opcionais pesquisados:\n" + lines
    )


def _validate_ecgsim_export_root(path_raw: str) -> tuple[bool, str]:
    """True e mensagem se a pasta tem model + ecgs; mensagem distingue export mínimo ECGsim 3.x vs. parcial."""
    p = os.path.abspath(os.path.expanduser((path_raw or "").strip()))
    if not p or not os.path.isdir(p):
        return False, "Caminho inválido ou pasta inexistente."
    if not os.path.isdir(os.path.join(p, "model")):
        return False, "Falta a subpasta `model` — confirme que é a raiz do export (não só `ecgs`)."
    if not os.path.isdir(os.path.join(p, "ecgs")):
        return False, "Falta a subpasta `ecgs`."
    root = _dashboard_project_dir()
    vmsg = _ventricle_status_message(root, p)
    if vtri.case_dir_has_minimal_ecgsim3_export(p):
        return True, f"Export ECGsim 3.x reconhecido (mínimo). {vmsg}"
    return True, f"Estrutura parcial (model + ecgs). {vmsg}"


def _export_path_flags(path_abs: str) -> tuple[bool, bool, bool]:
    """has_model_dir, has_ecgs_dir, export_mínimo_ECGsim3 (user.source + .refECG)."""
    if not path_abs or not os.path.isdir(path_abs):
        return False, False, False
    m = os.path.isdir(os.path.join(path_abs, "model"))
    e = os.path.isdir(os.path.join(path_abs, "ecgs"))
    v = bool(m and e and vtri.case_dir_has_minimal_ecgsim3_export(path_abs))
    return m, e, v


def _running_inside_streamlit() -> bool:
    """True quando o script é executado pelo runtime do Streamlit."""
    try:
        from streamlit.runtime.scriptrunner import get_script_run_ctx

        return get_script_run_ctx() is not None
    except (ImportError, AttributeError):
        return False


def _dir_csv_fingerprint(proc_dir_abs: str) -> str:
    """Assinatura dos ficheiros .csv na pasta (invalida cache quando há alterações)."""
    if not os.path.isdir(proc_dir_abs):
        return ""
    root = _dashboard_project_dir()
    raw_abs = os.path.normpath(os.path.abspath(os.path.join(root, _RAW_DIR)))
    if os.path.normpath(os.path.abspath(proc_dir_abs)) == raw_abs:
        names = pre.list_raw_csv_files(proc_dir_abs)
    else:
        names = sorted(f for f in os.listdir(proc_dir_abs) if f.endswith(".csv"))
    parts: List[str] = []
    for fn in names:
        path = os.path.join(proc_dir_abs, fn)
        try:
            parts.append(f"{fn}:{os.path.getmtime(path):.9f}")
        except OSError:
            parts.append(f"{fn}:err")
    return "|".join(parts)


@st.cache_data(show_spinner=False)
def list_processed_csv_paths(proc_dir_abs: str, dir_fingerprint: str) -> List[str]:
    """Lista ordenada de caminhos absolutos para cada .csv em proc_dir."""
    _ = dir_fingerprint  # faz parte da chave de cache (invalida quando os CSV mudam)
    if not os.path.isdir(proc_dir_abs):
        return []
    root = _dashboard_project_dir()
    raw_abs = os.path.normpath(os.path.abspath(os.path.join(root, _RAW_DIR)))
    if os.path.normpath(os.path.abspath(proc_dir_abs)) == raw_abs:
        names = pre.list_raw_csv_files(proc_dir_abs)
    else:
        names = sorted(f for f in os.listdir(proc_dir_abs) if f.endswith(".csv"))
    return [os.path.join(proc_dir_abs, fn) for fn in names]


def _compute_summary_core(paths: List[str]) -> Tuple[pd.DataFrame, List[str]]:
    """Constrói DataFrame arquivo/tempo_ativacao e recolhe ficheiros com erro."""
    rows: List[dict] = []
    failed: List[str] = []
    for path in paths:
        fn = os.path.basename(path)
        try:
            data = pd.read_csv(path)
            t = data["tempo"].values
            s = data["sinal"].values
            t_act, _, _ = detect_activation(t, s, benchmark=False)
            rows.append({"arquivo": fn, "tempo_ativacao": float(t_act)})
        except Exception:
            failed.append(fn)
    df = pd.DataFrame(rows)
    return df, failed


def _annotate_summary_outliers(
    df: pd.DataFrame,
    *,
    physiologic_low_s: float = 0.0,
    physiologic_high_s: float = 0.15,
) -> pd.DataFrame:
    if df.empty:
        out = df.copy()
        out["is_outlier_iqr"] = False
        out["is_outlier_physiologic"] = False
        out["is_outlier"] = False
        return out
    out = df.copy()
    vals = out["tempo_ativacao"].to_numpy(dtype=np.float64)
    iqr_mask = robust_outlier_mask(vals)
    phys_mask = (vals < physiologic_low_s) | (vals > physiologic_high_s)
    out["is_outlier_iqr"] = iqr_mask
    out["is_outlier_physiologic"] = phys_mask
    out["is_outlier"] = iqr_mask | phys_mask
    return out


def _summary_to_csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8")


def _summary_to_xlsx_bytes(df: pd.DataFrame) -> bytes:
    bio = io.BytesIO()
    with pd.ExcelWriter(bio, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="summary")
    return bio.getvalue()


@st.cache_data(show_spinner="A carregar resumo dos sinais…")
def compute_summary_df(proc_dir_abs: str, dir_fingerprint: str) -> Tuple[pd.DataFrame, List[str]]:
    """Agrega tempo de ativação por ficheiro (mesma lógica que o dashboard Tkinter)."""
    _ = dir_fingerprint  # chave de cache em conjunto com proc_dir_abs
    paths = list_processed_csv_paths(proc_dir_abs, dir_fingerprint)
    return _compute_summary_core(paths)


@st.cache_data(show_spinner="A carregar sinal selecionado…")
def load_signal_activation(path: str, mtime: float) -> Tuple[pd.Series, pd.Series, float, "object"]:
    """Lê CSV, estima ativação e devolve t, s, t_act e derivada (tensor/array). mtime força invalidação."""
    del mtime  # só participa na chave de cache
    data = pd.read_csv(path)
    t = data["tempo"].values.ravel()
    s = data["sinal"].values.ravel()
    t_act, ds, t_used = detect_activation(t, s, benchmark=False)
    return pd.Series(t_used), pd.Series(s), float(t_act), ds


def _backend_caption() -> str:
    """Texto informativo sobre motores (só leitura)."""
    pre.configure_backend()
    return (
        f"Dispositivo: {pre.COMPUTE_DEVICE_LABEL}  |  "
        f"Motor vetorial: {pre.VECTOR_ENGINE}  |  "
        f"CuPy GPU: {pre.GPU_AVAILABLE}  |  "
        f"PyTorch CUDA: {pre.TORCH_CUDA_AVAILABLE}"
    )


def _plotly_chart(fig: go.Figure) -> None:
    """Compatível com Streamlit recente (width='stretch') e versões anteriores."""
    try:
        st.plotly_chart(fig, width="stretch", config={"displaylogo": False})
    except TypeError:
        st.plotly_chart(fig, use_container_width=True, config={"displaylogo": False})


def _apply_dark_chart_theme(fig: go.Figure) -> None:
    """Cores e grelhas consistentes com o tema escuro da app."""
    fig.update_layout(
        template=PLOT_TEMPLATE,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor=CHART_PLOT_BG,
        font=dict(
            color=CHART_FONT,
            size=12,
            family="'Segoe UI', 'Inter', system-ui, sans-serif",
        ),
        title_font=dict(size=17, color="#f1f5f9"),
    )
    fig.update_xaxes(
        gridcolor=CHART_GRID,
        zerolinecolor=CHART_GRID,
        tickfont=dict(color=CHART_MUTED),
        title_font=dict(color="#cbd5e1", size=12),
    )
    fig.update_yaxes(
        gridcolor=CHART_GRID,
        zerolinecolor=CHART_GRID,
        tickfont=dict(color=CHART_MUTED),
        title_font=dict(color="#cbd5e1", size=12),
    )


def _section_title(label: str) -> None:
    """Título de secção com hierarquia visual (HTML + CSS global)."""
    st.markdown(
        f'<p class="section-title">{html.escape(label)}</p>',
        unsafe_allow_html=True,
    )


def _fig_signal_derivative(t, s, ds_np, t_act: float, title: str) -> go.Figure:
    """Dois painéis: sinal e derivada ds/dt com linha vertical no instante de ativação."""
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.08,
        row_heights=[0.55, 0.45],
        subplot_titles=("Sinal", "Derivada (d/dt)"),
    )
    fig.add_trace(
        go.Scatter(x=t, y=s, mode="lines", name="Sinal", line=dict(color=COLOR_SIGNAL, width=2)),
        row=1,
        col=1,
    )
    fig.add_vline(
        x=t_act,
        line_width=1.5,
        line_dash="dash",
        line_color=COLOR_VLINE,
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=t,
            y=ds_np,
            mode="lines",
            name="Derivada",
            line=dict(color=COLOR_DERIV, width=1.35),
        ),
        row=2,
        col=1,
    )
    fig.add_vline(x=t_act, line_width=1.5, line_dash="dash", line_color=COLOR_VLINE, row=2, col=1)
    fig.update_xaxes(title_text="Tempo (s)", row=2, col=1)
    fig.update_yaxes(title_text="Amplitude", row=1, col=1)
    fig.update_yaxes(title_text="d/dt", row=2, col=1)
    fig.update_layout(
        title=dict(text=title, font=dict(size=17, color="#f1f5f9")),
        height=540,
        margin=dict(l=52, r=28, t=78, b=52),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
            font=dict(size=11, color=CHART_MUTED),
            bgcolor="rgba(15,23,42,0.6)",
            bordercolor="rgba(148,163,184,0.22)",
            borderwidth=1,
        ),
        hovermode="x unified",
    )
    _apply_dark_chart_theme(fig)
    fig.update_annotations(font=dict(color="#cbd5e1", size=13))
    return fig


def _fig_activation_bars(df: pd.DataFrame) -> go.Figure:
    """Barras: comparação de tempos de ativação entre ficheiros."""
    marker_colors = np.where(df.get("is_outlier", False), "#fb7185", COLOR_BARS)
    fig = go.Figure(data=[go.Bar(x=df["arquivo"], y=df["tempo_ativacao"], marker=dict(color=marker_colors, line=dict(color=COLOR_BARS_LINE, width=1)), name="t_ativação")])
    fig.update_layout(
        title=dict(text="Comparação de tempos de ativação", font=dict(size=17, color="#f1f5f9")),
        xaxis_title="Ficheiro",
        yaxis_title="Tempo de ativação (s)",
        height=420,
        margin=dict(l=52, r=28, t=68, b=128),
        showlegend=False,
    )
    fig.update_xaxes(tickangle=-42)
    _apply_dark_chart_theme(fig)
    return fig


def _fig_activation_histogram(df: pd.DataFrame) -> go.Figure:
    """Histograma da distribuição dos tempos de ativação."""
    n = len(df)
    # bins adaptativos: poucos ficheiros → menos bins
    nbins = max(5, min(30, int(max(1, round(n**0.5) * 2))))
    fig = go.Figure(
        data=[
            go.Histogram(
                x=df["tempo_ativacao"],
                nbinsx=nbins,
                marker=dict(color=COLOR_HIST, line=dict(color="rgba(56,189,248,0.35)", width=1)),
                opacity=0.9,
            )
        ]
    )
    fig.update_layout(
        title=dict(text="Distribuição dos tempos de ativação", font=dict(size=17, color="#f1f5f9")),
        xaxis_title="Tempo de ativação (s)",
        yaxis_title="Contagem",
        height=400,
        margin=dict(l=52, r=28, t=68, b=52),
        showlegend=False,
    )
    _apply_dark_chart_theme(fig)
    return fig


def _sync_workflow_metadata(project_root: str, case_dir: str | None = None) -> int:
    """Executa ``ecgsim_workflow.py sync``; devolve código de saída."""
    script = os.path.join(project_root, "src", "ecgsim_workflow.py")
    env = os.environ.copy()
    env["ECGSIM_PROJECT_ROOT"] = project_root
    env.setdefault("PYTHONUTF8", "1")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    if case_dir:
        env["ECGSIM_CASE_DIR"] = case_dir
    proc = subprocess.run(
        [sys.executable, script, "sync"],
        cwd=project_root,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return int(proc.returncode)


def _render_teaching_platform_section() -> None:
    """Importação (ZIP / ficheiros), cópia de pastas, catálogo local e checklist de qualidade."""
    root = _dashboard_project_dir()
    with st.expander(
        "Plataforma didática — importar casos, catálogo local e qualidade dos dados",
        expanded=False,
    ):
        st.markdown(
            "**Fluxo sugerido:** 1) Importar ou indicar o export do ECGsim → 2) Definir caso ativo → "
            "3) Executar `python run.py main` (pipeline) → 4) Voltar ao dashboard para explorar sinais."
        )

        st.subheader("Importar ZIP (export completo)")
        zip_up = st.file_uploader("Arquivo .zip", type=["zip"], key="ECGSIM_IMPORT_ZIP_FILE")
        zip_label = st.text_input("Nome amigável (opcional)", key="ECGSIM_IMPORT_ZIP_LABEL", placeholder="Meu caso exportado")
        if st.button("Importar ZIP para `cases/`", key="ECGSIM_IMPORT_ZIP_BTN"):
            if not zip_up:
                st.warning("Selecione um ficheiro ZIP.")
            else:
                try:
                    raw = zip_up.getvalue()
                    rec = case_mgr.import_zip_bytes(
                        root,
                        raw,
                        filename=getattr(zip_up, "name", "upload.zip") or "upload.zip",
                        display_name=(zip_label or "").strip() or "import_zip",
                    )
                    st.success(f"Caso importado: `{rec['id']}` → `{rec['case_dir']}`")
                    _append_ecgsim_setup_log("IMPORT_ZIP", ok=True, case_id=rec["id"], path=rec["case_dir"])
                    st.session_state["ECGSIM_ACTIVE_CASE_ID"] = rec["id"]
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))
                    _append_ecgsim_setup_log("IMPORT_ZIP", ok=False, msg=str(exc)[:400])

        st.subheader("Ficheiros soltos (.mat, .refECG, .tri, .csv)")
        loose = st.file_uploader(
            "Um ou vários ficheiros",
            accept_multiple_files=True,
            key="ECGSIM_IMPORT_LOOSE_FILES",
        )
        loose_label = st.text_input("Nome do conjunto (opcional)", key="ECGSIM_IMPORT_LOOSE_LABEL", placeholder="Anexos parciais")
        if st.button("Guardar ficheiros em `cases/.../partial`", key="ECGSIM_IMPORT_LOOSE_BTN"):
            if not loose:
                st.warning("Selecione ficheiros.")
            else:
                files: dict[str, bytes] = {}
                for f in loose:
                    files[f.name] = f.getvalue()
                try:
                    rec = case_mgr.save_loose_uploads(
                        root,
                        files,
                        display_name=(loose_label or "").strip() or "upload_parcial",
                    )
                    st.info(rec.get("validation_message", "Guardado."))
                    st.caption(f"Pasta: `{rec['case_dir']}`")
                    _append_ecgsim_setup_log("IMPORT_LOOSE", ok=True, case_id=rec["id"])
                    st.session_state["ECGSIM_ACTIVE_CASE_ID"] = rec["id"]
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

        st.subheader("Copiar pasta externa para o projeto")
        st.caption("Útil quando o export já está numa pasta local (não ZIP). Exige export mínimo ECGsim 3.x.")
        ext_src = st.text_input("Caminho completo da pasta do caso", key="ECGSIM_IMPORT_COPY_SRC")
        ext_label = st.text_input("Nome amigável (opcional)", key="ECGSIM_IMPORT_COPY_LABEL")
        c1, c2 = st.columns(2)
        with c1:
            if st.button("Copiar para `cases/`", key="ECGSIM_IMPORT_COPY_BTN"):
                if not (ext_src or "").strip():
                    st.warning("Indique o caminho.")
                else:
                    try:
                        rec = case_mgr.copy_case_into_project(
                            root,
                            ext_src.strip(),
                            (ext_label or "").strip() or os.path.basename(ext_src.strip()),
                        )
                        st.success(f"Cópia concluída: `{rec['id']}` → `{rec['case_dir']}`")
                        _append_ecgsim_setup_log("IMPORT_COPY", ok=True, case_id=rec["id"], path=rec["case_dir"])
                        st.session_state["ECGSIM_ACTIVE_CASE_ID"] = rec["id"]
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))
        with c2:
            if st.button("Só registar referência (sem copiar)", key="ECGSIM_IMPORT_REG_EXT_BTN"):
                if not (ext_src or "").strip():
                    st.warning("Indique o caminho.")
                else:
                    try:
                        rec = case_mgr.register_external_case(
                            root,
                            ext_src.strip(),
                            (ext_label or "").strip() or os.path.basename(ext_src.strip()),
                        )
                        st.success(f"Registado: `{rec['id']}` — validação={'OK' if rec.get('validation_ok') else 'incompleta'}")
                        _append_ecgsim_setup_log("IMPORT_REGISTER", ok=bool(rec.get("validation_ok")), case_id=rec["id"])
                        st.session_state["ECGSIM_ACTIVE_CASE_ID"] = rec["id"]
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))

        st.subheader("Catálogo de casos (`analysis_export/cases_index.json`)")
        cases = case_mgr.list_cases(root)
        if not cases:
            st.info("Ainda não há casos importados ou registados.")
        else:
            rows = []
            for c in cases:
                rows.append(
                    {
                        "id": c.get("id"),
                        "nome": c.get("display_name"),
                        "armazenamento": c.get("storage"),
                        "pasta": c.get("case_dir"),
                        "export_ok": c.get("flags", {}).get("minimal_export"),
                    }
                )
            st.dataframe(pd.DataFrame(rows), width="stretch")
            labels = [f"{c.get('display_name', '?')} — {c.get('id')}" for c in cases]
            pick = st.selectbox("Escolher caso", options=labels, key="ECGSIM_CATALOG_PICK")
            idx = labels.index(pick) if pick in labels else 0
            picked = cases[idx]
            if st.button("Definir como caso ativo (`ecgsim_case_dir.txt`)", key="ECGSIM_CATALOG_ACTIVATE"):
                cdir = picked.get("case_dir") or ""
                if not cdir or not os.path.isdir(cdir):
                    st.error("Pasta do caso inválida.")
                else:
                    case_mgr.set_active_case_dir(root, cdir)
                    st.session_state["ECGSIM_ACTIVE_CASE_ID"] = picked.get("id", "")
                    st.session_state["ECGSIM_CASE_DIR_INPUT"] = cdir
                    rc = _sync_workflow_metadata(root, cdir)
                    if rc != 0:
                        st.warning(f"sync terminou com código {rc}.")
                    else:
                        st.success("Caso ativo atualizado. Pode executar `python run.py main`.")
                    _append_ecgsim_setup_log("CATALOG_ACTIVATE", ok=True, case_id=picked.get("id"), path=cdir)
                    st.rerun()

        st.subheader("Checklist — caso ativo")
        active = (
            os.environ.get("ECGSIM_CASE_DIR", "").strip()
            or _read_saved_ecgsim_case_dir()
            or (st.session_state.get("ECGSIM_CASE_DIR_INPUT") or "").strip()
        )
        if not active:
            st.warning("Nenhum caso ativo: importe ou grave o caminho em «Parâmetros ECGsim».")
        else:
            try:
                canon = pre.resolve_ecgsim_case_dir_or_raise(active)
            except RuntimeError as exc:
                st.error(str(exc))
            else:
                flags = eimp.export_flags(canon, project_root=root)
                st.markdown("\n".join(teach_x.checklist_from_flags(flags)))
                ok_mesh, vmsg = _validate_ecgsim_export_root(canon)
                if ok_mesh:
                    st.caption(vmsg)

        st.subheader("Registar snapshot da análise no catálogo")
        snap_id = (st.session_state.get("ECGSIM_ACTIVE_CASE_ID") or "").strip()
        if not snap_id:
            st.caption("Ative um caso pelo catálogo ou importação para associar o snapshot.")
        else:
            if st.button("Registar métricas atuais (resumo) no histórico do caso", key="ECGSIM_SNAPSHOT_HIST"):
                case_mgr.append_analysis_history(
                    snap_id,
                    {
                        "source": "dashboard",
                        "proc_dir": get_proc_dir(),
                        "note": "Snapshot manual — ver `analysis_export/cases_index.json`",
                    },
                    project_root=root,
                )
                st.success(f"Histórico atualizado para `{snap_id}`.")


def _streamlit_app_main() -> None:
    """Corpo da aplicação Streamlit (executado apenas dentro do runtime Streamlit)."""
    warnings.filterwarnings(
        "ignore",
        message=".*use_container_width.*",
        category=DeprecationWarning,
    )
    st.set_page_config(
        page_title="ECGsim — Análise",
        layout="wide",
        initial_sidebar_state="collapsed",
    )

    if os.environ.get("ECGSIM_SETUP_MODE", "").strip() == "1":
        alt_mesh = vtri.describe_optional_mesh_only_for_viz(_dashboard_project_dir())
        if alt_mesh.get("configured"):
            if alt_mesh.get("valid"):
                st.warning(
                    f"[ECGsim] ECGSIM_VENTRICLE_MESH_ALT: {alt_mesh.get('path')!r} — {alt_mesh.get('message')}"
                )
            else:
                st.warning(
                    f"[ECGsim] ECGSIM_VENTRICLE_MESH_ALT inválido ou inexistente: "
                    f"{alt_mesh.get('path')!r} — {alt_mesh.get('message', '')}"
                )

    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=DM+Sans:ital,opsz,wght@0,9..40,400;0,9..40,600;0,9..40,700&display=swap');
        html, body, [class*="css"]  {
          font-family: 'DM Sans', 'Segoe UI', system-ui, sans-serif;
        }
        .stApp {
          background: linear-gradient(165deg, #070b12 0%, #0f1629 42%, #0a1020 100%);
          color: #e2e8f0;
        }
        [data-testid="stHeader"] {
          background: rgba(7, 11, 18, 0.72);
          backdrop-filter: blur(10px);
        }
        [data-testid="stDecoration"] { display: none; }
        .block-container {
          padding-top: 1.85rem;
          padding-bottom: 3rem;
          max-width: 1320px;
        }
        .hero-title {
          font-size: clamp(1.9rem, 3.2vw, 2.75rem);
          font-weight: 700;
          letter-spacing: -0.03em;
          color: #f8fafc;
          margin: 0 0 0.4rem 0;
          line-height: 1.12;
        }
        .hero-tagline {
          font-size: 1.08rem;
          color: #94a3b8;
          margin: 0 0 1.1rem 0;
          max-width: 48rem;
          line-height: 1.55;
        }
        .backend-pill {
          display: inline-block;
          font-size: 0.82rem;
          color: #cbd5e1;
          background: rgba(30, 41, 59, 0.58);
          border: 1px solid rgba(96, 165, 250, 0.24);
          border-radius: 999px;
          padding: 0.4rem 1rem;
          margin-bottom: 1.65rem;
        }
        .section-title {
          font-size: 1.06rem;
          font-weight: 600;
          color: #94a3b8;
          text-transform: uppercase;
          letter-spacing: 0.1em;
          margin: 2.1rem 0 1rem 0;
          padding-left: 0.9rem;
          border-left: 4px solid #60a5fa;
        }
        div[data-testid="stMetricContainer"] {
          background: linear-gradient(155deg, rgba(30, 41, 59, 0.75) 0%, rgba(15, 23, 42, 0.9) 100%);
          border: 1px solid rgba(96, 165, 250, 0.22);
          border-radius: 14px;
          padding: 1.15rem 1rem 1.2rem 1rem;
          box-shadow: 0 12px 40px rgba(0, 0, 0, 0.38), inset 0 1px 0 rgba(255, 255, 255, 0.045);
        }
        div[data-testid="stMetricLabel"] {
          color: #94a3b8 !important;
          font-size: 0.84rem !important;
        }
        div[data-testid="stMetricValue"] {
          color: #f1f5f9 !important;
          font-size: 1.48rem !important;
          font-weight: 600 !important;
        }
        div[data-testid="stMetricDelta"] { color: #94a3b8 !important; }
        hr {
          margin: 1.85rem 0;
          border: none;
          height: 1px;
          background: linear-gradient(90deg, transparent, rgba(96, 165, 250, 0.28), transparent);
        }
        [data-testid="stPlotlyChart"] {
          border-radius: 14px;
          border: 1px solid rgba(96, 165, 250, 0.2);
          box-shadow: 0 8px 36px rgba(0, 0, 0, 0.35);
          background: #131a2a;
          overflow: hidden;
        }
        div[data-baseweb="select"] > div {
          background-color: rgba(30, 41, 59, 0.88) !important;
          border-color: rgba(96, 165, 250, 0.28) !important;
          border-radius: 10px !important;
        }
        [data-testid="stAlert"] {
          border-radius: 12px;
          background: rgba(30, 41, 59, 0.65) !important;
          border: 1px solid rgba(148, 163, 184, 0.2) !important;
        }
        .activation-readout {
          font-size: 0.95rem;
          color: #cbd5e1;
          margin-top: 0.65rem;
          padding: 0.55rem 0.85rem;
          background: rgba(30, 41, 59, 0.45);
          border-radius: 10px;
          border-left: 3px solid #22d3ee;
          display: inline-block;
        }
        label[data-testid="stWidgetLabel"] { color: #cbd5e1 !important; }
        </style>
        """,
        unsafe_allow_html=True,
    )

    pre.configure_backend()

    st.markdown(
        """
        <h1 class="hero-title">Dashboard de Análise de Eletrogramas Cardíacos</h1>
        <p class="hero-tagline">
          Visualização de sinais processados, derivadas e tempos de ativação para revisão e análise agregada.
        </p>
        """,
        unsafe_allow_html=True,
    )
    st.markdown(
        f'<p class="backend-pill">{html.escape(_backend_caption())}</p>',
        unsafe_allow_html=True,
    )

    _render_teaching_platform_section()

    st.markdown("##### Fluxo pedagógico rápido")
    fc1, fc2, fc3, fc4 = st.columns(4)
    with fc1:
        st.markdown("**1.** Importar ZIP ou pasta")
    with fc2:
        st.markdown("**2.** Ativar caso")
    with fc3:
        st.markdown("**3.** `python run.py main`")
    with fc4:
        st.markdown("**4.** Explorar abaixo")

    st.session_state.setdefault("ECGSIM_DATA_SOURCE", "processed")
    st.session_state.setdefault("ECGSIM_DATA_CSV_OVERRIDE", "")

    with st.expander("Parâmetros ECGsim / pipeline e origem dos dados", expanded=True):
        st.subheader("Pasta do export do ECGsim")
        st.caption(
            "Indique a pasta **raiz** do export ECGsim 3.0.1 (com `model` e `ecgs`), ou uma pasta **invólucro** "
            "que contenha um único caso exportado (ex.: só `normal_male` por baixo). "
            "O `run.py` / `main.py` usam o caminho canónico (`ecgsim_case_dir.txt` ou `ECGSIM_CASE_DIR`)."
        )
        if "_ecgsim_case_dir_seeded" not in st.session_state:
            env_case = os.environ.get("ECGSIM_CASE_DIR", "").strip()
            st.session_state["ECGSIM_CASE_DIR_INPUT"] = env_case or _read_saved_ecgsim_case_dir()
            st.session_state["_ecgsim_case_dir_seeded"] = True
        # Recarregar: só pode alterar a key antes do st.text_input (regra do Streamlit).
        if st.session_state.pop("_ecgsim_reload_case_path", False):
            env_case = os.environ.get("ECGSIM_CASE_DIR", "").strip()
            st.session_state["ECGSIM_CASE_DIR_INPUT"] = env_case or _read_saved_ecgsim_case_dir()
        st.text_input(
            "Caminho completo da pasta do caso",
            key="ECGSIM_CASE_DIR_INPUT",
            placeholder="Ex.: pasta_do_caso/normal_male",
            help="Copie o caminho a partir do Explorador de ficheiros (barra de endereço). Use a pasta raiz do export, não a subpasta ecgs.",
        )
        st.checkbox(
            "Confirmo que o caminho é a pasta raiz do export ECGsim (contém as pastas model e ecgs; não é só …\\ecgs).",
            key="ECGSIM_CONFIRM_CASE_PATH",
            help="Obrigatório antes de guardar, para evitar endereçamento errado.",
        )
        c_val, c_save, c_reload = st.columns([1, 1, 1])
        with c_val:
            if st.button("Validar caminho", help="Verifica pastas e ficheiros sem gravar"):
                raw_v = (st.session_state.get("ECGSIM_CASE_DIR_INPUT") or "").strip()
                if not raw_v:
                    st.error("Indique um caminho.")
                else:
                    try:
                        canon_v = pre.resolve_ecgsim_case_dir_or_raise(raw_v)
                    except RuntimeError as exc:
                        _append_ecgsim_setup_log(
                            "VALIDATE",
                            ok=False,
                            path=raw_v,
                            has_model=False,
                            has_ecgs=False,
                            has_ventricle_tri=False,
                            msg=_truncate_log_field(str(exc), 400),
                        )
                        st.error(str(exc))
                    else:
                        hm, he, hv = _export_path_flags(canon_v)
                        ok_v, msg_v = _validate_ecgsim_export_root(canon_v)
                        _append_ecgsim_setup_log(
                            "VALIDATE",
                            ok=ok_v,
                            path=canon_v,
                            has_model=hm,
                            has_ecgs=he,
                            has_ventricle_tri=hv,
                            msg=_truncate_log_field(msg_v, 400),
                        )
                        if ok_v:
                            if os.path.normcase(os.path.normpath(canon_v)) != os.path.normcase(
                                os.path.normpath(os.path.abspath(os.path.expanduser(raw_v)))
                            ):
                                st.caption(
                                    f"Caminho canónico do export (ECGsim 3.0.1): `{canon_v}` — "
                                    "a pasta indicada era um invólucro com um único caso válido."
                                )
                            st.success(msg_v)
                        else:
                            st.error(msg_v)
        with c_save:
            can_save = bool(st.session_state.get("ECGSIM_CONFIRM_CASE_PATH"))
            if st.button(
                "Guardar pasta no projeto",
                type="primary",
                disabled=not can_save,
                help="Grava ecgsim_case_dir.txt e atualiza metadados (sync). Exige confirmação acima.",
            ):
                raw = (st.session_state.get("ECGSIM_CASE_DIR_INPUT") or "").strip()
                abs_case = ""
                if not raw:
                    st.error("Indique um caminho.")
                else:
                    try:
                        abs_case = pre.resolve_ecgsim_case_dir_or_raise(raw)
                    except RuntimeError as exc:
                        st.error(str(exc))
                        _append_ecgsim_setup_log(
                            "SAVE_BLOCKED",
                            ok=False,
                            path=raw,
                            has_model=False,
                            has_ecgs=False,
                            has_ventricle_tri=False,
                            msg=_truncate_log_field(str(exc), 400),
                        )
                        abs_case = ""
                if abs_case:
                    ok, vmsg = _validate_ecgsim_export_root(abs_case)
                    hm, he, hv = _export_path_flags(abs_case)
                    if not ok:
                        st.error(vmsg)
                        _append_ecgsim_setup_log(
                            "SAVE_BLOCKED",
                            ok=False,
                            path=abs_case,
                            has_model=hm,
                            has_ecgs=he,
                            has_ventricle_tri=hv,
                            msg=_truncate_log_field(vmsg, 400),
                        )
                    else:
                        txt_path = _ecgsim_case_dir_txt_path()
                        try:
                            with open(txt_path, "w", encoding="utf-8") as fh:
                                fh.write(abs_case + "\n")
                        except OSError as exc:
                            st.error(f"Não foi possível gravar {txt_path!r}: {exc}")
                            _append_ecgsim_setup_log(
                                "SAVE_IO_ERROR",
                                path=abs_case,
                                error=str(exc)[:400],
                            )
                        else:
                            st.success(vmsg)
                            if os.path.normcase(os.path.normpath(abs_case)) != os.path.normcase(
                                os.path.normpath(os.path.abspath(os.path.expanduser(raw)))
                            ):
                                st.caption(
                                    f"Gravado o caminho canónico (ECGsim 3.0.1): `{abs_case}` "
                                    "(pasta invólucro com um único export válido)."
                                )
                            else:
                                st.caption(f"Gravado em `{_CASE_DIR_TXT}`.")
                            rp = _dashboard_project_dir()
                            script = os.path.join(rp, "src", "ecgsim_workflow.py")
                            env = os.environ.copy()
                            env["ECGSIM_PROJECT_ROOT"] = rp
                            env["ECGSIM_CASE_DIR"] = abs_case
                            env.setdefault("PYTHONUTF8", "1")
                            env.setdefault("PYTHONIOENCODING", "utf-8")
                            proc = subprocess.run(
                                [sys.executable, script, "sync"],
                                cwd=rp,
                                env=env,
                                capture_output=True,
                                text=True,
                                encoding="utf-8",
                                errors="replace",
                            )
                            sync_rc = int(proc.returncode)
                            _append_ecgsim_setup_log(
                                "SAVE_OK",
                                path=abs_case,
                                txt_rel=_CASE_DIR_TXT,
                                sync_exit=sync_rc,
                                has_model=hm,
                                has_ecgs=he,
                                has_ventricle_tri=hv,
                                msg=_truncate_log_field(vmsg, 400),
                            )
                            if proc.returncode != 0:
                                _append_ecgsim_setup_log(
                                    "SYNC_WARNING",
                                    sync_exit=sync_rc,
                                    detail=_truncate_log_field(
                                        (proc.stderr or proc.stdout or "").strip(),
                                        800,
                                    ),
                                )
                                st.warning(
                                    (proc.stderr or proc.stdout or "sync falhou").strip()[:2000]
                                )
                            st.rerun()
        with c_reload:
            if st.button("Recarregar do ficheiro", help=f"Lê de novo `{_CASE_DIR_TXT}` e variável de ambiente"):
                st.session_state["_ecgsim_reload_case_path"] = True
                st.rerun()
        st.caption(
            f"Registo de validações e gravações: `{_SETUP_LOG}` (na pasta do projeto, texto UTF-8)."
        )

        st.radio(
            "Pasta de ficheiros CSV",
            options=["processed", "raw"],
            format_func=lambda k: (
                "Pós-processados (data_processed)"
                if k == "processed"
                else "Brutos / extraídos (data_raw)"
            ),
            horizontal=True,
            key="ECGSIM_DATA_SOURCE",
            help="Altera apenas a origem dos CSV no dashboard. Para voltar a processar sinais, execute: python run.py main",
        )
        meta = _load_ecgsim_run_params()
        if meta:
            st.subheader("Parâmetros registados (ecgsim_workflow.py sync)")
            st.json(meta, expanded=False)
        else:
            st.info(
                "Ainda não existe `analysis_export/ecgsim_run_params.json`. "
                "Na raiz do projeto execute: `python run.py workflow sync`"
            )
        col_a, col_b = st.columns(2)
        with col_a:
            if st.button("Atualizar metadados agora", help="Executa ecgsim_workflow.py sync neste projeto"):
                rp = _dashboard_project_dir()
                script = os.path.join(rp, "src", "ecgsim_workflow.py")
                env = os.environ.copy()
                env["ECGSIM_PROJECT_ROOT"] = rp
                proc = subprocess.run(
                    [sys.executable, script, "sync"],
                    cwd=rp,
                    env=env,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                )
                if proc.returncode == 0:
                    st.success("Metadados atualizados. Recarregue a página ou aguarde o rerun.")
                    st.rerun()
                else:
                    st.error((proc.stderr or proc.stdout or "Erro desconhecido").strip()[:4000])
        with col_b:
            low_def = 50.0
            if meta and "ECGSIM_LOWPASS_HZ" in meta:
                try:
                    low_def = float(meta["ECGSIM_LOWPASS_HZ"])
                except (TypeError, ValueError):
                    pass
            try:
                low_def = float(os.environ.get("ECGSIM_LOWPASS_HZ", str(low_def)))
            except ValueError:
                pass
            st.number_input(
                "Limite superior do passa-banda ECG (Hz) — ECGSIM_LOWPASS_HZ",
                min_value=1.0,
                max_value=500.0,
                value=float(low_def),
                step=1.0,
                key="ecgsim_lowpass_hint",
                help="Passa-banda ~5–fc Hz no pré-processamento (SciPy). Valor de referência para o próximo main.py.",
            )
            st.caption(
                "Tipos de dados: os CSV do dashboard usam colunas `tempo` e `sinal`. "
                "`python run.py main` converte `ecgs/*.refECG` para `data_raw/refecg_*.csv` (ver `refecg_io.py`); "
                "`python run.py workflow refecg-sync` faz o mesmo sem correr o pipeline completo. "
                "Se existirem `ecgsim_aligned_lead_*.csv` e `ECGSIM_PREFER_ALIGNED_MAT_CSV=1`, o pré-processamento "
                "usa só esses ficheiros. O comando `digitize` é opcional e apenas converte imagem para `tempo,sinal`."
            )

        st.divider()
        st.subheader("Laudo em PDF (pipeline)")
        st.caption(
            "Gera o PDF com capa, texto de origem/processamento e diagrama de fluxo — equivalente a "
            "`py export_pipeline_layout_pdf.py` na raiz do projeto."
        )
        rp_pdf = _dashboard_project_dir()
        _default_laudo_rel = os.path.join("analysis_export", "ecgsim_pipeline_layout.pdf")
        st.text_input(
            "Caminho do ficheiro PDF (relativo à raiz do projeto ou absoluto)",
            value=_default_laudo_rel,
            key="ECGSIM_LAUDO_PDF_PATH",
            help="Por defeito gravado em analysis_export/ na raiz do projeto.",
        )
        if st.button("Gerar laudo em PDF", key="ECGSIM_GEN_LAUDO_PDF"):
            try:
                from export_pipeline_layout_pdf import build_pdf

                raw = (st.session_state.get("ECGSIM_LAUDO_PDF_PATH") or _default_laudo_rel).strip()
                if os.path.isabs(raw):
                    out_abs = os.path.abspath(os.path.expanduser(raw))
                else:
                    out_abs = os.path.normpath(os.path.join(rp_pdf, raw))
                path_done = build_pdf(
                    out_abs,
                    proc_dir_override=get_proc_dir(),
                    selected_file=(st.session_state.get("ECGSIM_SIGNAL_CHOICE") or ""),
                    name_filter=(st.session_state.get("ECGSIM_NAME_FILTER") or ""),
                    only_outliers=bool(st.session_state.get("ECGSIM_ONLY_OUTLIERS", False)),
                )
                with open(path_done, "rb") as fh:
                    st.session_state["_ECGSIM_LAUDO_PDF_BYTES"] = fh.read()
                st.session_state["_ECGSIM_LAUDO_PDF_NAME"] = os.path.basename(path_done)
                st.success(f"PDF gerado: `{path_done}`")
            except Exception as exc:
                st.session_state.pop("_ECGSIM_LAUDO_PDF_BYTES", None)
                st.session_state.pop("_ECGSIM_LAUDO_PDF_NAME", None)
                st.error(f"Falha ao gerar PDF: {exc}")
        if st.session_state.get("_ECGSIM_LAUDO_PDF_BYTES"):
            st.download_button(
                label="Descarregar último laudo (PDF)",
                data=st.session_state["_ECGSIM_LAUDO_PDF_BYTES"],
                file_name=st.session_state.get("_ECGSIM_LAUDO_PDF_NAME", "ecgsim_pipeline_layout.pdf"),
                mime="application/pdf",
                key="ECGSIM_DL_LAUDO_PDF",
            )

    proc_dir = get_proc_dir()
    fp = _dir_csv_fingerprint(proc_dir)

    if not os.path.isdir(proc_dir):
        st.error(f"Pasta {proc_dir!r} não existe. Execute o pipeline (python run.py main) primeiro.")
        return

    summary_df, failed_files = compute_summary_df(proc_dir, fp)
    paths = list_processed_csv_paths(proc_dir, fp)

    if not paths:
        st.info(f"Nenhum ficheiro .csv em {proc_dir!r}.")
        return

    if failed_files:
        st.warning("Ficheiros excluídos do resumo por erro ao ler/analisar: " + ", ".join(failed_files))

    with st.expander("Parâmetros metodológicos (rastreabilidade)", expanded=False):
        st.markdown(
            "- Detecção padrão: `ecg_qrs_robust` na janela QRS `0.02-0.12 s`.\n"
            "- Método principal interno: `argmin(ds/dt)` com fallback para `argmax(|ds/dt|)` em baixa qualidade.\n"
            "- Pré-processamento: detrend por média, Butterworth passa-banda 4ª ordem (~5-ECGSIM_LOWPASS_HZ Hz), normalização vetorial por pico absoluto.\n"
            "- Etapa `digitize`: opcional; usada apenas quando a origem é imagem e não CSV nativo."
        )

    summary_df = _annotate_summary_outliers(summary_df)
    summary_df = summary_df.sort_values("tempo_ativacao", ascending=True).reset_index(drop=True)

    # --- Métricas em 6 colunas (cartões via CSS) ---
    n_ok = len(summary_df)
    with st.container():
        _section_title("Resumo quantitativo")
        c1, c2, c3, c4, c5, c6 = st.columns(6, gap="small")
        with c1:
            st.metric("Total de sinais analisados", f"{n_ok}")
        if n_ok == 0:
            with c2:
                st.metric("Tempo médio de ativação", "—")
            with c3:
                st.metric("Tempo mínimo", "—")
            with c4:
                st.metric("Tempo máximo", "—")
            with c5:
                st.metric("Mediana", "—")
            with c6:
                st.metric("Outliers", "—")
        else:
            mean_t = float(summary_df["tempo_ativacao"].mean())
            min_t = float(summary_df["tempo_ativacao"].min())
            max_t = float(summary_df["tempo_ativacao"].max())
            med_t = float(summary_df["tempo_ativacao"].median())
            out_n = int(summary_df["is_outlier"].sum())
            with c2:
                st.metric("Tempo médio de ativação", f"{mean_t:.6f} s")
            with c3:
                st.metric("Tempo mínimo", f"{min_t:.6f} s")
            with c4:
                st.metric("Tempo máximo", f"{max_t:.6f} s")
            with c5:
                st.metric("Mediana", f"{med_t:.6f} s")
            with c6:
                st.metric("Outliers", f"{out_n}")

    if n_ok > 0:
        with st.container():
            c7, c8, c9 = st.columns(3, gap="small")
            std_t = float(summary_df["tempo_ativacao"].std(ddof=0))
            p95_t = float(np.percentile(summary_df["tempo_ativacao"].to_numpy(dtype=np.float64), 95))
            iqr_t = float(
                np.percentile(summary_df["tempo_ativacao"].to_numpy(dtype=np.float64), 75)
                - np.percentile(summary_df["tempo_ativacao"].to_numpy(dtype=np.float64), 25)
            )
            with c7:
                st.metric("Desvio padrão", f"{std_t:.6f} s")
            with c8:
                st.metric("p95", f"{p95_t:.6f} s")
            with c9:
                st.metric("IQR", f"{iqr_t:.6f} s")

    st.divider()

    # --- Seleção de ficheiro ---
    _section_title("Explorar registo")
    labels = [os.path.basename(p) for p in paths]
    cflt1, cflt2 = st.columns([2, 1])
    with cflt1:
        name_filter = st.text_input(
            "Filtro por nome de ficheiro",
            value="",
            key="ECGSIM_NAME_FILTER",
            help="Filtra a lista de ficheiros por substring (ex.: refecg ou lead_02).",
        ).strip().lower()
    with cflt2:
        only_outliers = st.checkbox("Mostrar apenas outliers", value=False, key="ECGSIM_ONLY_OUTLIERS")
    view_df = summary_df.copy()
    if name_filter:
        view_df = view_df[view_df["arquivo"].str.lower().str.contains(name_filter, na=False)]
    if only_outliers:
        view_df = view_df[view_df["is_outlier"]]
    filtered_labels = view_df["arquivo"].tolist() if not view_df.empty else labels
    choice = st.selectbox(
        "Ficheiro de sinal",
        options=filtered_labels,
        index=0,
        help="Escolha um CSV em data_processed para atualizar os gráficos abaixo.",
    )
    st.session_state["ECGSIM_SIGNAL_CHOICE"] = choice
    chosen_path = paths[labels.index(choice)]

    try:
        mtime = os.path.getmtime(chosen_path)
    except OSError:
        mtime = 0.0

    t_series, s_series, t_act, ds = load_signal_activation(chosen_path, mtime)
    t = t_series.values
    s = s_series.values
    ds_np = _ds_to_numpy(ds)

    _section_title("Visualização do sinal")
    fig_sig = _fig_signal_derivative(t, s, ds_np, t_act, choice)
    _plotly_chart(fig_sig)
    st.markdown(
        f'<p class="activation-readout">Instante de ativação estimado: <strong>{t_act:.6f}</strong> s</p>',
        unsafe_allow_html=True,
    )

    if st.checkbox("Comparar método alternativo (ecg_argmin_ddt)", value=False):
        cmp_data = compare_activation_methods(t, s, baseline_method="ecg_argmax_abs_ddt", compare_method="ecg_argmin_ddt")
        st.caption(
            f"Concordância local: baseline={cmp_data['t_base_s']:.6f} s | alternativo={cmp_data['t_compare_s']:.6f} s | "
            f"|Δt|={cmp_data['delta_t_abs_s']:.6f} s"
        )

    with st.expander("Estatística avançada, correlação entre leads e interpretação didática", expanded=False):
        deep_df = dana.batch_deep_metrics_for_csv_dir(proc_dir)
        if deep_df.empty:
            st.caption("Sem dados para métricas profundas.")
        else:
            st.dataframe(deep_df, width="stretch")
            if st.checkbox("Mostrar matriz de correlação entre CSV (amostra)", value=False, key="ECGSIM_SHOW_CORR"):
                corr_df, _labels = dana.correlation_across_files(proc_dir)
                if corr_df.empty:
                    st.info("Correlação indisponível (menos de 2 sinais válidos).")
                else:
                    st.dataframe(corr_df.round(3), width="stretch")
            st.subheader("Sensibilidade ao passa-banda (ficheiro selecionado acima)")
            try:
                sens = dana.sensitivity_lowpass_grid(t, s)
                st.dataframe(sens, width="stretch")
            except Exception as exc:
                st.caption(f"Sensibilidade indisponível: {exc}")
        for line in teach_x.explain_from_summary_and_deep(summary_df, deep_df if not deep_df.empty else None):
            st.markdown(line)

    st.divider()

    # --- Gráficos globais (comparação + distribuição) ---
    if n_ok > 0:
        _section_title("Análise agregada")
        col_a, col_b = st.columns(2, gap="large")
        with col_a:
            _plotly_chart(_fig_activation_bars(view_df if not view_df.empty else summary_df))
        with col_b:
            _plotly_chart(_fig_activation_histogram(view_df if not view_df.empty else summary_df))
        if int(summary_df["is_outlier"].sum()) > 0:
            out_df = summary_df[summary_df["is_outlier"]][["arquivo", "tempo_ativacao", "is_outlier_iqr", "is_outlier_physiologic"]]
            st.warning("Sinais potencialmente atípicos detectados.")
            st.dataframe(out_df, width="stretch")
        st.download_button(
            label="Exportar resumo (CSV)",
            data=_summary_to_csv_bytes(summary_df),
            file_name="ecgsim_activation_summary.csv",
            mime="text/csv",
            key="ECGSIM_DL_SUMMARY_CSV",
        )
        try:
            xlsx_bytes = _summary_to_xlsx_bytes(summary_df)
            st.download_button(
                label="Exportar resumo (Excel)",
                data=xlsx_bytes,
                file_name="ecgsim_activation_summary.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                key="ECGSIM_DL_SUMMARY_XLSX",
            )
        except Exception:
            st.info("Exportação Excel indisponível no ambiente atual; CSV continua disponível.")

        if st.checkbox("Relatório de concordância (baseline vs alternativo)", value=False):
            cmp_rows = []
            for path in paths:
                try:
                    data = pd.read_csv(path)
                    t_i = data["tempo"].values
                    s_i = data["sinal"].values
                    cmp_row = compare_activation_methods(t_i, s_i)
                    cmp_rows.append(
                        {
                            "arquivo": os.path.basename(path),
                            "t_base_s": cmp_row["t_base_s"],
                            "t_compare_s": cmp_row["t_compare_s"],
                            "delta_t_abs_s": cmp_row["delta_t_abs_s"],
                        }
                    )
                except Exception:
                    continue
            if cmp_rows:
                cmp_df = pd.DataFrame(cmp_rows).sort_values("delta_t_abs_s", ascending=False)
                stats = summarize_activation_deltas(cmp_df["delta_t_abs_s"].to_numpy(dtype=np.float64))
                st.caption(
                    f"Concordância global: média |Δt|={stats['mean_abs_s']:.6f} s | "
                    f"p95 |Δt|={stats['p95_abs_s']:.6f} s | máx |Δt|={stats['max_abs_s']:.6f} s"
                )
                st.dataframe(cmp_df, width="stretch")
            else:
                st.info("Sem dados suficientes para relatório de concordância.")
    else:
        st.info("Sem dados válidos para gráficos de comparação ou histograma.")


def run_dashboard(proc_dir: str | None = None) -> None:
    """
    Abre o dashboard no browser (servidor Streamlit em subprocesso).

    Quando `proc_dir` é indicado (ex.: desde main.py), define ECGSIM_PROC_DIR
    para o subprocesso. Para desenvolvimento direto, prefira:

        streamlit run src/dashboard.py
    """
    env = os.environ.copy()
    env.setdefault("PYTHONUTF8", "1")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    if proc_dir:
        env[_ENV_PROC] = os.path.abspath(proc_dir)
    from ecgsim_paths import repo_root_str

    script_path = os.path.abspath(__file__)
    cmd = [sys.executable, "-m", "streamlit", "run", script_path]
    subprocess.run(cmd, env=env, cwd=repo_root_str())


if _running_inside_streamlit():
    _streamlit_app_main()
elif __name__ == "__main__":
    run_dashboard(None)
