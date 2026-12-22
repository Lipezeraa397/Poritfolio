#!/usr/bin/env python3
"""
Smoke test + log único: cria export ECGsim 3.x mínimo sintético (sem ventricle.tri, com heart.tri),
grava ecgsim_aligned.mat de exemplo, corre validação Python, sync, debug_ecgsim_pipeline,
pré-processamento e análise (sem Streamlit).

Saída: analysis_export/debug_full_system_run.log (e debug_pipeline_report.json).

Uso (na raiz do projeto):
  python src/run_debug_full_log.py
"""

from __future__ import annotations

import io
import os
import subprocess
import sys
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from scipy.io import savemat


def _root() -> str:
    from ecgsim_paths import repo_root_str

    return repo_root_str()


def _log_section(fh: io.TextIOBase, title: str) -> None:
    line = "=" * 72
    fh.write(f"\n{line}\n  {title}\n{line}\n")


def _ensure_smoke_case(case_dir: str) -> None:
    """Export mínimo: model/heart.tri (MBF ASCII), sem ventricle.tri; ecgs/*.refECG; user.source."""
    model = os.path.join(case_dir, "model")
    ecgs = os.path.join(case_dir, "ecgs")
    vb = os.path.join(case_dir, "ventricular_beats", "beat1")
    os.makedirs(model, exist_ok=True)
    os.makedirs(ecgs, exist_ok=True)
    os.makedirs(vb, exist_ok=True)

    heart = os.path.join(model, "heart.tri")
    if not os.path.isfile(heart):
        # 3 vértices, 1 triângulo (formato ASCII loadtri / validate_mbf_tri_mesh)
        txt = (
            "3\n"
            "1 0 0 0\n"
            "2 1 0 0\n"
            "3 0 1 0\n"
            "1\n"
            "1 1 2 3\n"
        )
        with open(heart, "w", encoding="utf-8") as w:
            w.write(txt)

    ref = os.path.join(ecgs, "smoke.refECG")
    if not os.path.isfile(ref):
        L, T = 1, 200
        lines = [f"{L} {T}", " ".join(f"{0.001 * np.sin(0.1 * i):.6f}" for i in range(T))]
        with open(ref, "w", encoding="utf-8", newline="\n") as w:
            w.write("\n".join(lines) + "\n")

    us = os.path.join(vb, "user.source")
    if not os.path.isfile(us):
        with open(us, "wb") as w:
            w.write(b"0\n")


def _write_mat_and_marker(root: str, case_dir: str) -> None:
    ae = os.path.join(root, "analysis_export")
    os.makedirs(ae, exist_ok=True)
    mat_path = os.path.join(ae, "ecgsim_aligned.mat")
    n = 500
    t = np.linspace(0, 1.0, n, dtype=np.float64)
    ecg = np.column_stack(
        [
            np.sin(2 * np.pi * 1.2 * t),
            np.cos(2 * np.pi * 1.2 * t),
            0.3 * np.sin(2 * np.pi * 5 * t),
        ]
    ).astype(np.float64)
    savemat(mat_path, {"time": t, "ECG": ecg}, do_compression=False)

    marker = os.path.join(ae, "ecgsim_aligned_case.txt")
    with open(marker, "w", encoding="utf-8") as w:
        w.write(os.path.abspath(case_dir).strip() + "\n")

    raw = os.path.join(root, "data_raw")
    os.makedirs(raw, exist_ok=True)
    for k in (1, 2, 3):
        p = os.path.join(raw, f"ecgsim_aligned_lead_{k:02d}.csv")
        pd.DataFrame({"tempo": t, "sinal": ecg[:, k - 1]}).to_csv(p, index=False)


def main() -> int:
    root = _root()
    os.chdir(root)
    if root not in sys.path:
        sys.path.insert(0, root)

    case_dir = os.path.join(root, "analysis_export", "debug_smoke_workspace", "case1")
    log_path = os.path.join(root, "analysis_export", "debug_full_system_run.log")
    json_path = os.path.join(root, "analysis_export", "debug_pipeline_report.json")

    os.makedirs(os.path.dirname(case_dir), exist_ok=True)
    _ensure_smoke_case(case_dir)
    _write_mat_and_marker(root, case_dir)

    os.environ["ECGSIM_CASE_DIR"] = os.path.abspath(case_dir)
    os.environ.setdefault("MPLBACKEND", "Agg")
    # Garantir fallback por defeito (heart.tri)
    os.environ.pop("ECGSIM_VENTRICLE_TRI_FALLBACK", None)

    buf = io.StringIO()

    def tee(msg: str = "") -> None:
        buf.write(msg + "\n")

    with open(log_path, "w", encoding="utf-8") as log:
        log.write(
            f"ECGsim pipeline — log de depuração agregado\n"
            f"UTC: {datetime.now(timezone.utc).isoformat()}\n"
            f"Projeto: {root}\n"
            f"ECGSIM_CASE_DIR (sintético): {case_dir}\n"
        )

        _log_section(log, "1) Validação export + malha ventricular (srcventricle_tri)")
        log.flush()
        s1 = io.StringIO()
        with redirect_stdout(s1), redirect_stderr(s1):
            import srcventricle_tri as vtri

            vtri.validate_case_for_pipeline_or_raise(case_dir, root)
            r = vtri.resolve_valid_ventricle_tri_mesh(case_dir)
            print("resolve_valid_ventricle_tri_mesh:", r[0] if r else None)
        block = s1.getvalue()
        log.write(block)
        tee(block)

        _log_section(log, "2) ecgsim_workflow sync (ecgsim_run_params.json)")
        log.flush()
        p = subprocess.run(
            [sys.executable, os.path.join(root, "src", "ecgsim_workflow.py"), "sync"],
            cwd=root,
            env={**os.environ, "ECGSIM_PROJECT_ROOT": root},
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        log.write(p.stdout or "")
        log.write(p.stderr or "")
        tee((p.stdout or "") + (p.stderr or ""))
        if p.returncode != 0:
            log.write(f"\n[ERRO] sync exit {p.returncode}\n")
            log.flush()
            with open(log_path, "a", encoding="utf-8") as tail:
                tail.write(buf.getvalue())
            print(buf.getvalue())
            return p.returncode

        _log_section(log, "3) refecg_io — .refECG → data_raw/refecg_*.csv")
        log.flush()
        s2 = io.StringIO()
        with redirect_stdout(s2), redirect_stderr(s2):
            from refecg_io import sync_refecg_csvs_from_case

            n = sync_refecg_csvs_from_case(case_dir, os.path.join(root, "data_raw"))
            print(f"sync_refecg_csvs_from_case → {n} ficheiro(s)")
        block = s2.getvalue()
        log.write(block)
        tee(block)

        _log_section(log, "4) debug_ecgsim_pipeline.py (--json)")
        log.flush()
        p2 = subprocess.run(
            [
                sys.executable,
                os.path.join(root, "src", "debug_ecgsim_pipeline.py"),
                "--json",
                json_path,
            ],
            cwd=root,
            env={**os.environ, "ECGSIM_PROJECT_ROOT": root},
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        log.write(p2.stdout or "")
        log.write(p2.stderr or "")
        tee((p2.stdout or "") + (p2.stderr or ""))

        _log_section(log, "5) Pré-processamento + análise (sem dashboard)")
        log.flush()
        s3 = io.StringIO()
        with redirect_stdout(s3), redirect_stderr(s3):
            from srcanalysis import batch_analysis
            from srcpreprocess import batch_preprocess, configure_backend

            configure_backend()
            proc = os.path.join(root, "data_processed")
            os.makedirs(proc, exist_ok=True)
            batch_preprocess(
                os.path.join(root, "data_raw"),
                proc,
                benchmark=True,
                parallel=False,
            )
            batch_analysis(proc, benchmark=True, show_plot=False)
        block = s3.getvalue()
        log.write(block)
        tee(block)

        ok_debug = p2.returncode == 0
        _log_section(log, "Resumo")
        log.write(
            f"debug_ecgsim_pipeline.py código de saída: {p2.returncode} "
            f"({'OK' if ok_debug else 'FALHOU'})\n"
            f"Relatório JSON: {json_path}\n"
        )
        log.flush()

    print(f"[ECGsim] Log completo gravado em:\n  {log_path}")
    print(f"[ECGsim] Relatório JSON:\n  {json_path}")
    return p2.returncode


if __name__ == "__main__":
    raise SystemExit(main())
