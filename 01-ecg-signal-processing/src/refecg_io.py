#!/usr/bin/env python3
"""
Leitura de ficheiros .refECG (ECGsim 3.x) e exportação para CSV em data_raw/.

Formato matricial típico (manual ECGSIM — matrix files):
  - Linha 1: L T  (L derivações = linhas seguintes, T amostras no tempo)
  - L linhas com T valores (espaço ou vírgula); tempo implícito com fs (default 1000 Hz).

Ordem 12‑lead (igual ao .ecg no manual): V1–V6, aVR, aVL, aVF, I, II, III.

Variáveis de ambiente (sync em lote):
  ECGSIM_REFECG_FS — frequência de amostragem Hz (default 1000)
  ECGSIM_REFECG_LEAD — vazio = todas as derivações (um CSV tempo,sinal por lead); ex.: II = só essa
  ECGSIM_REFECG_SYNC_FORCE — 1 para regravar mesmo se CSV mais recente que .refECG
"""

from __future__ import annotations

import glob
import os
import re
from typing import List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

# Ordem das linhas no 12‑lead ECGsim (manual .ecg / .refECG Matrix)
DEFAULT_LEAD_NAMES_12: List[str] = [
    "V1",
    "V2",
    "V3",
    "V4",
    "V5",
    "V6",
    "aVR",
    "aVL",
    "aVF",
    "I",
    "II",
    "III",
]


def _tokenize_numeric_line(line: str) -> List[float]:
    line = line.strip()
    if not line or line.startswith("#"):
        return []
    line = line.replace(",", " ")
    parts = re.split(r"\s+", line.strip())
    out: List[float] = []
    for p in parts:
        if not p:
            continue
        try:
            out.append(float(p))
        except ValueError:
            return []
    return out


def parse_refecg_matrix(path: str, *, fs_hz: float = 1000.0) -> pd.DataFrame:
    """
    Lê .refECG no formato L×T (primeira linha L T; seguem L linhas com T floats).
    Devolve DataFrame com colunas time, <lead_0>, ...
    """
    with open(path, encoding="utf-8", errors="replace") as fh:
        raw_lines = [ln.rstrip("\n\r") for ln in fh]
    lines = [ln.strip() for ln in raw_lines if ln.strip() and not ln.strip().startswith("#")]
    if not lines:
        raise ValueError(f"{path!r}: ficheiro vazio.")

    head = _tokenize_numeric_line(lines[0])
    if len(head) < 2:
        raise ValueError(f"{path!r}: cabeçalho L T inválido na primeira linha numérica.")
    L, T = int(head[0]), int(head[1])
    if L <= 0 or T <= 0:
        raise ValueError(f"{path!r}: L={L}, T={T} inválidos.")

    matrix: List[List[float]] = []
    idx = 1
    while len(matrix) < L and idx < len(lines):
        row = _tokenize_numeric_line(lines[idx])
        idx += 1
        if not row:
            continue
        if len(row) != T:
            raise ValueError(
                f"{path!r}: linha de dados com {len(row)} valores, esperado T={T}."
            )
        matrix.append(row)

    if len(matrix) != L:
        raise ValueError(f"{path!r}: esperadas {L} linhas de dados, obtidas {len(matrix)}.")

    arr = np.asarray(matrix, dtype=np.float64)
    time = np.arange(T, dtype=np.float64) / float(fs_hz)
    if L <= 12:
        names = DEFAULT_LEAD_NAMES_12[:L]
    else:
        names = [f"lead_{i + 1}" for i in range(L)]

    data = {"time": time}
    for i, name in enumerate(names):
        data[name] = arr[i, :]
    return pd.DataFrame(data)


def parse_refecg_rows_time_first(path: str) -> Optional[pd.DataFrame]:
    """
    Modo heurístico: cada linha com ≥2 floats; primeira coluna = tempo, resto = derivações.
    Ignora linhas que não convertam integralmente.
    """
    rows: List[List[float]] = []
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            vals = _tokenize_numeric_line(line)
            if len(vals) < 2:
                continue
            rows.append(vals)
    if len(rows) < 2:
        return None
    maxc = max(len(r) for r in rows)
    if maxc != min(len(r) for r in rows):
        return None
    n_lead = maxc - 1
    if n_lead <= 0:
        return None
    arr = np.asarray(rows, dtype=np.float64)
    time = arr[:, 0]
    if n_lead <= 12:
        names = DEFAULT_LEAD_NAMES_12[:n_lead]
    else:
        names = [f"lead_{i + 1}" for i in range(n_lead)]
    data = {"time": time}
    for j, name in enumerate(names):
        data[name] = arr[:, j + 1]
    return pd.DataFrame(data)


def parse_refecg(path: str, *, fs_hz: float = 1000.0) -> pd.DataFrame:
    """Tenta matriz L×T; se falhar, tenta layout tempo + colunas."""
    try:
        return parse_refecg_matrix(path, fs_hz=fs_hz)
    except (ValueError, OSError):
        pass
    alt = parse_refecg_rows_time_first(path)
    if alt is not None:
        return alt
    raise ValueError(f"{path!r}: não foi possível interpretar como .refECG ECGsim.")


def _sanitize_lead_filename(name: str) -> str:
    return re.sub(r"[^\w.\-]+", "_", name, flags=re.UNICODE).strip("_") or "lead"


def refecg_to_csv(
    filepath: str,
    output_csv: str,
    *,
    fs_hz: float = 1000.0,
    lead: Optional[str] = None,
    wide: bool = False,
) -> pd.DataFrame:
    """
    Converte .refECG para CSV.

    - ``lead`` definido (ex. ``\"II\"``): grava ``output_csv`` com colunas ``tempo``, ``sinal``.
    - ``lead`` None e ``wide=False`` (default): grava um CSV por derivação em ``output_csv`` —
      ``output_csv`` deve ser um caminho base (directório + prefixo) ou use ``refecg_export_per_lead``.
    - ``wide=True``: um único CSV multi-coluna time,I,II,... em ``output_csv``.

    Para uso simples com um único ficheiro de saída, prefira ``refecg_export_per_lead`` ou passe ``lead``.
    """
    df = parse_refecg(filepath, fs_hz=fs_hz)
    return refecg_dataframe_to_outputs(df, output_csv, lead=lead, wide=wide)


def refecg_dataframe_to_outputs(
    df: pd.DataFrame,
    output_csv: str,
    *,
    lead: Optional[str] = None,
    wide: bool = False,
) -> pd.DataFrame:
    """Escreve CSV(s) a partir de DataFrame já parseado (colunas time + leads)."""
    lead_cols = [c for c in df.columns if c != "time"]
    if not lead_cols:
        raise ValueError("DataFrame sem colunas de derivação.")

    out_abs = os.path.abspath(output_csv)
    os.makedirs(os.path.dirname(out_abs) or ".", exist_ok=True)

    if wide:
        df.to_csv(out_abs, index=False)
        return df

    if lead is not None:
        ln = lead.strip()
        if ln not in df.columns:
            raise ValueError(f"Derivação {ln!r} não encontrada; disponíveis: {lead_cols}")
        out = pd.DataFrame({"tempo": df["time"].values, "sinal": df[ln].values})
        out.to_csv(out_abs, index=False)
        return out

    # Um CSV por derivação: output_csv = directório ou prefixo de caminho
    # Convenção: se output_csv termina em .csv, usar como prefixo (remover sufixo)
    if output_csv.lower().endswith(".csv"):
        base, _ = os.path.splitext(out_abs)
    else:
        base = out_abs.rstrip(os.sep)
        os.makedirs(base, exist_ok=True)
        base = os.path.join(base, "refecg_export")

    stem = os.path.basename(base)
    parent = os.path.dirname(base) or "."
    os.makedirs(parent, exist_ok=True)
    for col in lead_cols:
        fn = os.path.join(parent, f"{stem}_{_sanitize_lead_filename(col)}.csv")
        pd.DataFrame({"tempo": df["time"].values, "sinal": df[col].values}).to_csv(
            fn, index=False
        )
    return df


def refecg_export_per_lead(
    filepath: str,
    output_dir: str,
    *,
    file_prefix: str,
    fs_hz: float = 1000.0,
    lead: Optional[str] = None,
) -> List[str]:
    """
    Exporta .refECG para ``output_dir`` com prefixo ``file_prefix``.
    Se ``lead`` é None: ``{file_prefix}_V1.csv``, ... (tempo,sinal).
    Se ``lead`` é uma derivação: um único ``{file_prefix}_{lead}.csv``.
    Devolve lista de caminhos gravados.
    """
    df = parse_refecg(filepath, fs_hz=fs_hz)
    os.makedirs(output_dir, exist_ok=True)
    written: List[str] = []
    lead_cols = [c for c in df.columns if c != "time"]

    if lead is not None:
        ln = lead.strip()
        if ln not in df.columns:
            raise ValueError(f"Derivação {ln!r} não encontrada; disponíveis: {lead_cols}")
        path = os.path.join(output_dir, f"{file_prefix}_{_sanitize_lead_filename(ln)}.csv")
        pd.DataFrame({"tempo": df["time"].values, "sinal": df[ln].values}).to_csv(path, index=False)
        written.append(path)
        return written

    for col in lead_cols:
        path = os.path.join(output_dir, f"{file_prefix}_{_sanitize_lead_filename(col)}.csv")
        pd.DataFrame({"tempo": df["time"].values, "sinal": df[col].values}).to_csv(path, index=False)
        written.append(path)
    return written


def to_wide_csv(df: pd.DataFrame, path: str) -> None:
    """Grava DataFrame parseado (time + leads) num único CSV largo."""
    out = df.rename(columns={"time": "time"})
    out.to_csv(os.path.abspath(path), index=False)


def _refecg_fs_hz() -> float:
    raw = os.environ.get("ECGSIM_REFECG_FS", "1000").strip()
    try:
        v = float(raw)
    except ValueError:
        v = 1000.0
    return max(1.0, min(v, 1_000_000.0))


def _refecg_lead_env() -> Optional[str]:
    s = os.environ.get("ECGSIM_REFECG_LEAD", "").strip()
    return s or None


def _refecg_force() -> bool:
    return os.environ.get("ECGSIM_REFECG_SYNC_FORCE", "0").strip() == "1"


def sync_refecg_csvs_from_case(case_dir: str, raw_dir: str) -> int:
    """
    Converte ``ecgs/*.refECG`` do caso ECGsim para CSV em ``raw_dir``.

    Respeita ``ECGSIM_REFECG_FS``, ``ECGSIM_REFECG_LEAD``, ``ECGSIM_REFECG_SYNC_FORCE``.
    Devolve o número de ficheiros .refECG processados.
    """
    import srcpreprocess as pre

    resolved = pre.try_resolve_ecgsim_case_dir(case_dir.strip())
    if not resolved:
        return 0
    ecgs = os.path.join(resolved, "ecgs")
    if not os.path.isdir(ecgs):
        return 0

    pattern = os.path.join(ecgs, "*.refECG")
    paths = sorted(glob.glob(pattern)) + sorted(glob.glob(os.path.join(ecgs, "*.REFECG")))
    seen = set()
    uniq = []
    for p in paths:
        ap = os.path.normcase(os.path.abspath(p))
        if ap not in seen:
            seen.add(ap)
            uniq.append(p)
    paths = uniq

    fs_hz = _refecg_fs_hz()
    one_lead = _refecg_lead_env()
    force = _refecg_force()
    os.makedirs(raw_dir, exist_ok=True)

    n_done = 0
    for ref_path in paths:
        stem = os.path.splitext(os.path.basename(ref_path))[0]
        prefix = f"refecg_{stem}"
        try:
            df = parse_refecg(ref_path, fs_hz=fs_hz)
        except (OSError, ValueError) as exc:
            print(f"[ECGsim] Aviso: ignorar {ref_path!r} na sync refECG: {exc}")
            continue

        lead_cols = [c for c in df.columns if c != "time"]
        if one_lead:
            if one_lead not in df.columns:
                print(
                    f"[ECGsim] Aviso: ECGSIM_REFECG_LEAD={one_lead!r} não existe em {ref_path!r}; "
                    f"colunas: {lead_cols}"
                )
                continue
            expected = [
                os.path.join(raw_dir, f"{prefix}_{_sanitize_lead_filename(one_lead)}.csv")
            ]
        else:
            expected = [
                os.path.join(raw_dir, f"{prefix}_{_sanitize_lead_filename(c)}.csv")
                for c in lead_cols
            ]

        if not force:
            try:
                ref_mtime = os.path.getmtime(ref_path)
                if expected and all(os.path.isfile(p) for p in expected):
                    if all(os.path.getmtime(p) >= ref_mtime for p in expected):
                        continue
            except OSError:
                pass

        try:
            refecg_export_per_lead(
                ref_path,
                raw_dir,
                file_prefix=prefix,
                fs_hz=fs_hz,
                lead=one_lead,
            )
            n_done += 1
        except (OSError, ValueError) as exc:
            print(f"[ECGsim] Aviso: falha ao gravar refECG {ref_path!r}: {exc}")

    return n_done


def sync_refecg_csvs_from_project_root(project_root: str) -> int:
    """Resolve caso a partir de ECGSIM_CASE_DIR / ecgsim_case_dir.txt e sincroniza data_raw/."""
    import srcpreprocess as pre

    root = os.path.abspath(project_root)
    raw_dir = os.path.join(root, "data_raw")
    case = os.environ.get("ECGSIM_CASE_DIR", "").strip()
    if not case:
        p = os.path.join(root, "ecgsim_case_dir.txt")
        if os.path.isfile(p):
            try:
                with open(p, encoding="utf-8", errors="replace") as fh:
                    for line in fh:
                        s = line.strip()
                        if s and not s.startswith("#"):
                            case = s
                            break
            except OSError:
                pass
    if not case:
        print("[ECGsim] refecg-sync: sem ECGSIM_CASE_DIR nem ecgsim_case_dir.txt.")
        return 1
    r = pre.try_resolve_ecgsim_case_dir(case)
    if not r:
        print(f"[ECGsim] refecg-sync: pasta de caso inválida ou incompleta: {case!r}")
        return 1
    n = sync_refecg_csvs_from_case(r, raw_dir)
    print(f"[ECGsim] refecg-sync: processados {n} ficheiro(s) .refECG → {raw_dir}")
    return 0
