#!/usr/bin/env python3
"""
Depuração do pipeline ECGsim: verifica se a pasta do export, o .mat alinhado e os CSV
em data_raw/ estão coerentes e se os dados da simulação são lidos corretamente.

Uso:
  python debug_ecgsim_pipeline.py
  python debug_ecgsim_pipeline.py --json analysis_export/debug_pipeline_report.json
  python debug_ecgsim_pipeline.py --try-refresh   # opcional: repõe data_raw/ a partir do .mat
  python debug_ecgsim_pipeline.py --allow-legacy-csv   # não exige leads extraídos do .mat

Código de saída: 0 se os checks críticos passarem, 1 caso contrário.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple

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


def _print_section(title: str) -> None:
    print()
    print("=" * 72)
    print(f"  {title}")
    print("=" * 72)


def _safe_mtime(path: str) -> float | None:
    try:
        return os.path.getmtime(path)
    except OSError:
        return None


def main() -> int:
    root = _project_root()
    ap = argparse.ArgumentParser(description="Diagnóstico ECGsim: export, .mat, CSV e dados reais.")
    ap.add_argument(
        "--json",
        default="",
        help="Grava relatório estruturado em JSON (caminho relativo ou absoluto).",
    )
    ap.add_argument(
        "--try-refresh",
        action="store_true",
        help="Chama refresh_data_raw_from_aligned_mat (altera ficheiros em data_raw/).",
    )
    ap.add_argument("--quiet", action="store_true", help="Só erros no texto; detalhe vai para --json.")
    ap.add_argument(
        "--allow-legacy-csv",
        action="store_true",
        help="Não exige ecgsim_aligned_lead_*.csv (aceita só export manual ou exemplo em data_raw/).",
    )
    args = ap.parse_args()

    from ecgsim_run_log import run_log_path, start_run_log

    _lp = start_run_log(root, "debug_pipeline")
    if _lp and not args.quiet:
        print(f"[ECGsim] Log desta execução: {_lp}")

    report: Dict[str, Any] = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "project_root": root,
        "run_log_path": _lp or run_log_path() or None,
        "checks": {},
        "failures": [],
    }

    def fail(msg: str) -> None:
        report["failures"].append(msg)
        if not args.quiet:
            print(f"  [FALHA] {msg}")

    def ok(key: str, detail: Any = None) -> None:
        report["checks"][key] = {"ok": True, "detail": detail}
        if not args.quiet and detail is not None:
            print(f"  [OK] {key}: {detail}")

    def warn(key: str, msg: str) -> None:
        report["checks"][key] = {"ok": False, "warning": msg}
        if not args.quiet:
            print(f"  [AVISO] {key}: {msg}")

    if not args.quiet:
        _print_section("Depuração do pipeline ECGsim (dados reais vs. placeholders)")
        print(f"  Raiz do projeto: {root}")

    # --- Caso ECGsim ---
    case_dir = ""
    try:
        from srcpreprocess import require_ecgsim_case_dir

        case_dir = require_ecgsim_case_dir()
        ok("case_dir", case_dir)
    except RuntimeError as exc:
        fail(f"Pasta do caso: {exc}")
        case_dir = ""

    if case_dir:
        import srcventricle_tri as vtri

        ecgs = os.path.join(case_dir, "ecgs")
        model = os.path.join(case_dir, "model")
        tri = os.path.join(model, "ventricle.tri")
        user_src = vtri.canonical_user_source_path(case_dir)
        ref_ecgs = []
        if os.path.isdir(ecgs):
            ref_ecgs = sorted(
                f for f in os.listdir(ecgs) if f.lower().endswith(".refecg")
            )
        has_tri_file = os.path.isfile(tri)
        tri_mbf_ok = vtri.case_dir_has_valid_canonical_ventricle_tri(case_dir)
        resolved_mesh = vtri.resolve_valid_ventricle_tri_mesh(case_dir)
        minimal_ok = vtri.case_dir_has_minimal_ecgsim3_export(case_dir)
        report["export"] = {
            "ecgs_dir": ecgs,
            "user_source": user_src,
            "ecgsim3_minimal_export": minimal_ok,
            "ventricle_tri": tri,
            "ventricle_tri_exists": has_tri_file,
            "ventricle_tri_mbf_valid": tri_mbf_ok,
            "ventricle_tri_resolved_path": resolved_mesh[0] if resolved_mesh else None,
            "ventricle_tri_resolved_basename": (
                os.path.basename(resolved_mesh[0]) if resolved_mesh and resolved_mesh[0] else None
            ),
            "ventricle_search_paths": vtri.format_searched_paths_lines(root, case_dir),
            "refECG_files": ref_ecgs,
        }
        if not args.quiet:
            print(f"  Export mínimo ECGsim 3.x (model, ecgs, user.source, .refECG): {'sim' if minimal_ok else 'NÃO'}")
            print(f"  model/ventricle.tri (ficheiro): {'sim' if has_tri_file else 'NÃO'}")
            print(
                f"  Malha ventricular MBF em model/ (ventricle.tri ou ECGSIM_VENTRICLE_TRI_FALLBACK): "
                f"{'sim' if tri_mbf_ok else 'NÃO'}"
            )
            if resolved_mesh:
                print(f"  Malha resolvida: {resolved_mesh[0]!r}")
            if has_tri_file and not tri_mbf_ok:
                try:
                    vtri.validate_mbf_tri_mesh(tri)
                except ValueError as exc:
                    print(f"  [DETALHE] validação MBF: {exc}")
            print("  Caminhos considerados (ECGSIM_MODEL_DIR, projeto, caso):")
            for line in report["export"]["ventricle_search_paths"].splitlines():
                print(f"    {line}")
            print(f"  ecgs/*.refECG: {len(ref_ecgs)} ficheiro(s)" + (f" — {ref_ecgs[0]}" if ref_ecgs else ""))
        if not minimal_ok:
            fail(vtri.explain_minimal_ecgsim3_missing(case_dir))
        elif has_tri_file and not tri_mbf_ok:
            fail(
                "model/ventricle.tri existe mas não é uma malha MBF válida (ficheiro corrupto ou formato errado). "
                "Corrija ou remova o ficheiro; veja srcventricle_tri.py."
            )
        elif not tri_mbf_ok:
            warn(
                "malha_ventricular",
                "Sem model/ventricle.tri MBF válido — malha 3D e endoVER por geometria não disponíveis; "
                "TMP/ECG vêm de user.source e .refECG. Reexporte com geometria se precisar da malha.",
            )
        if not ref_ecgs:
            fail("Pasta ecgs/ sem ficheiros .refECG (sem eletrograma de simulação exportado).")

    # --- Marcador + JSON + .mat ---
    mat_path = os.path.join(root, "analysis_export", "ecgsim_aligned.mat")
    marker_path = os.path.join(root, "analysis_export", "ecgsim_aligned_case.txt")
    params_path = os.path.join(root, "analysis_export", "ecgsim_run_params.json")

    marker_text = ""
    if os.path.isfile(marker_path):
        try:
            with open(marker_path, encoding="utf-8") as mf:
                marker_text = mf.read().strip()
        except OSError as exc:
            warn("marker_read", str(exc))

    from srcpreprocess import _norm_case_path

    marker_match = bool(
        case_dir and marker_text and _norm_case_path(marker_text) == _norm_case_path(case_dir)
    )
    report["aligned_marker"] = {
        "path": marker_path,
        "exists": os.path.isfile(marker_path),
        "marked_case": marker_text or None,
        "matches_current_case": marker_match,
    }
    if os.path.isfile(marker_path):
        if marker_match:
            ok("ecgsim_aligned_case.txt", "caminho coincide com o caso atual")
        else:
            fail(
                "ecgsim_aligned_case.txt aponta para outro caso que o resolvido agora — "
                "o .mat pode ser de uma simulação antiga; execute matlab/batch_export.m de novo."
            )
    else:
        warn("ecgsim_aligned_case.txt", "em falta (batch_export.m antigo ou export manual)")

    json_resolved = ""
    if os.path.isfile(params_path):
        try:
            with open(params_path, encoding="utf-8") as fh:
                js = json.load(fh)
            json_resolved = (js.get("case_dir_resolved") or "").strip()
        except (OSError, json.JSONDecodeError) as exc:
            warn("ecgsim_run_params.json", str(exc))
    json_match = bool(
        case_dir and json_resolved and _norm_case_path(json_resolved) == _norm_case_path(case_dir)
    )
    report["run_params"] = {
        "path": params_path,
        "exists": os.path.isfile(params_path),
        "case_dir_resolved": json_resolved or None,
        "matches_current_case": json_match if json_resolved else None,
    }
    if json_resolved:
        if json_match:
            ok("ecgsim_run_params.json", "case_dir_resolved coincide com o caso atual")
        else:
            fail(
                "ecgsim_run_params.json tem outro case_dir_resolved — execute "
                "python run.py workflow sync após mudar a pasta do caso."
            )
    elif not args.quiet:
        print("  [INFO] ecgsim_run_params.json sem case_dir_resolved (normal antes do primeiro sync).")

    mat_ok = os.path.isfile(mat_path) and os.path.getsize(mat_path) >= 1024
    report["aligned_mat"] = {"path": mat_path, "exists": mat_ok, "bytes": os.path.getsize(mat_path) if mat_ok else 0}
    if not mat_ok:
        fail("analysis_export/ecgsim_aligned.mat em falta ou demasiado pequeno — execute o MATLAB (batch_export.m).")
    else:
        tri_mt: Tuple[float | None, float | None] = (None, None)
        if case_dir:
            import srcventricle_tri as vtri

            tri_p = os.path.join(case_dir, "model", "ventricle.tri")
            src_p = vtri.canonical_user_source_path(case_dir)
            if os.path.isfile(tri_p):
                src_mtime = _safe_mtime(tri_p)
                label = "ventricle.tri"
            else:
                src_mtime = _safe_mtime(src_p)
                label = "user.source"
            mat_mtime = _safe_mtime(mat_path)
            tri_mt = (src_mtime, mat_mtime)
            if src_mtime is not None and mat_mtime is not None and src_mtime > mat_mtime + 0.5:
                fail(
                    f"{label} é mais recente que ecgsim_aligned.mat — regenere o .mat no MATLAB (batch_export.m)."
                )
        ok(
            "ecgsim_aligned.mat",
            f"{os.path.getsize(mat_path)} bytes; mtime fonte export={tri_mt[0]}, mat={tri_mt[1]}",
        )

    # --- Ler .mat (mesma leitura que o pipeline) ---
    ecg_stats: Dict[str, Any] = {}
    if mat_ok:
        try:
            import numpy as np
            from scipy.io import loadmat

            from srcpreprocess import normalize_series_time_seconds

            raw = loadmat(mat_path, squeeze_me=True, struct_as_record=False)
            time = np.asarray(raw["time"], dtype=np.float64).ravel()
            time, t_note = normalize_series_time_seconds(time)
            ecg = np.asarray(raw["ECG"], dtype=np.float64)
            nt = int(time.size)
            if ecg.ndim == 2 and ecg.shape[0] != nt and ecg.shape[1] == nt:
                ecg = ecg.T
            tmp = raw.get("TMP")
            tmp_shape = list(np.asarray(tmp).shape) if tmp is not None else None
            if ecg.shape[0] != nt:
                fail(f"Forma ECG {ecg.shape} incompatível com len(time)={nt}.")
            else:
                col0 = np.asarray(ecg[:, 0], dtype=np.float64)
                ecg_stats = {
                    "Nt": nt,
                    "N_leads": int(ecg.shape[1]),
                    "time_span_s": float(time[-1] - time[0]) if nt > 1 else 0.0,
                    "time_note": t_note or None,
                    "lead0_mean": float(np.mean(col0)),
                    "lead0_std": float(np.std(col0)),
                    "lead0_nan": bool(np.any(np.isnan(col0))),
                    "TMP_shape": tmp_shape,
                }
                ok("leitura_ecgsim_aligned.mat", json.dumps(ecg_stats, ensure_ascii=False))
                if ecg_stats["lead0_nan"]:
                    fail("ECG contém NaN na primeira coluna.")
        except Exception as exc:
            fail(f"Erro ao ler ecgsim_aligned.mat: {exc!r}")

    # --- data_raw / lista do pipeline ---
    from srcpreprocess import list_raw_csv_files

    raw_dir = os.path.join(root, "data_raw")
    all_csv = sorted(f for f in os.listdir(raw_dir) if f.lower().endswith(".csv")) if os.path.isdir(raw_dir) else []
    pipe_csv = list_raw_csv_files(raw_dir) if os.path.isdir(raw_dir) else []
    has_aligned_lead = any(
        f.startswith("ecgsim_aligned_lead_") and f.lower().endswith(".csv") for f in all_csv
    )
    report["data_raw"] = {
        "all_csv_count": len(all_csv),
        "pipeline_csv_count": len(pipe_csv),
        "pipeline_files": pipe_csv,
        "has_ecgsim_aligned_lead_csv": has_aligned_lead,
        "example_csv_present": any(
            os.path.basename(f).lower() in ("exemplo.csv", "_dbg.csv") for f in all_csv
        ),
    }
    if not args.quiet:
        print(f"  data_raw: {len(all_csv)} .csv no total; {len(pipe_csv)} entram no main.py (filtro alinhado).")
        if pipe_csv:
            print(f"  Ficheiros usados no pré-processamento: {', '.join(pipe_csv[:6])}" + (" …" if len(pipe_csv) > 6 else ""))
        if pipe_csv and report["data_raw"]["example_csv_present"]:
            print("  [INFO] Existem CSV de exemplo na pasta; com ecgsim_aligned_lead_*.csv estes são ignorados no main.py.")

    if not args.allow_legacy_csv and not has_aligned_lead and all_csv:
        fail(
            "Sem ecgsim_aligned_lead_*.csv em data_raw/ — o main.py não está a usar ECG extraído do "
            "ecgsim_aligned.mat (dados da simulação alinhada). Execute o MATLAB (batch_export.m) e depois "
            "python run.py main, ou corra este script com --try-refresh. Para fluxo só com CSV manual: "
            "--allow-legacy-csv e defina ECGSIM_PREFER_ALIGNED_MAT_CSV=0 ao correr o main.py."
        )

    if not pipe_csv:
        fail(
            "Nenhum CSV será processado pelo main.py — falta ecgsim_aligned_lead_*.csv "
            "(corra o MATLAB + main.py ou export_ecg_lead_csv)."
        )
    else:
        # Ler primeiro CSV da lista do pipeline (o que o main usaria)
        import numpy as np
        import pandas as pd

        first = os.path.join(raw_dir, pipe_csv[0])
        df = pd.read_csv(first)
        t0 = np.asarray(df.iloc[:, 0], dtype=np.float64)
        s0 = np.asarray(df.iloc[:, 1], dtype=np.float64)
        report["sample_csv"] = {
            "file": pipe_csv[0],
            "rows": int(len(t0)),
            "t_min": float(np.min(t0)) if t0.size else None,
            "t_max": float(np.max(t0)) if t0.size else None,
            "s_mean": float(np.mean(s0)) if s0.size else None,
            "s_std": float(np.std(s0)) if s0.size else None,
        }
        ok("primeiro_csv_pipeline", report["sample_csv"])

    # --- Teste rápido: mesma função de ativação que a análise ---
    if mat_ok and "Nt" in ecg_stats and ecg_stats.get("N_leads"):
        try:
            import numpy as np
            from scipy.io import loadmat

            from srcanalysis import detect_activation
            from srcpreprocess import configure_backend, normalize_series_time_seconds

            configure_backend()
            raw = loadmat(mat_path, squeeze_me=True, struct_as_record=False)
            time = np.asarray(raw["time"], dtype=np.float64).ravel()
            time, _ = normalize_series_time_seconds(time)
            ecg = np.asarray(raw["ECG"], dtype=np.float64)
            if ecg.ndim == 2 and ecg.shape[0] != time.size and ecg.shape[1] == time.size:
                ecg = ecg.T
            s = np.asarray(ecg[:, 0], dtype=np.float64)
            # Janela curta no início (reduz custo em sinais longos)
            n = min(int(time.size), 5000)
            t_act, _, _ = detect_activation(time[:n], s[:n], benchmark=False, method="ecg_argmax_abs_ddt")
            report["activation_test"] = {
                "method": "ecg_argmax_abs_ddt",
                "window_samples": n,
                "t_activation_s": t_act,
            }
            ok("detect_activation (ECG col0, primeiras amostras)", f"t_ativação ≈ {float(t_act):.6f} s")
        except Exception as exc:
            fail(f"detect_activation sobre dados do .mat: {exc!r}")

    if args.try_refresh and case_dir:
        from srcpreprocess import refresh_data_raw_from_aligned_mat

        if not args.quiet:
            _print_section("Opção --try-refresh")
        r = refresh_data_raw_from_aligned_mat(root, case_dir)
        report["refresh_attempted"] = bool(r)
        if not args.quiet:
            print(f"  refresh_data_raw_from_aligned_mat → {r}")

    # --- Resumo ---
    failures = report["failures"]
    report["summary_ok"] = len(failures) == 0
    if not args.quiet:
        _print_section("Resumo")
        if report["summary_ok"]:
            print("  Estado: OK — export, .mat e CSV do pipeline parecem coerentes; cálculos usam dados do .mat alinhado.")
        else:
            print(f"  Estado: PROBLEMAS ({len(failures)}) — corrija as falhas acima antes de confiar nos resultados.")

    if args.json.strip():
        out_j = os.path.abspath(os.path.expanduser(args.json.strip()))
        os.makedirs(os.path.dirname(out_j) or ".", exist_ok=True)
        with open(out_j, "w", encoding="utf-8") as fh:
            json.dump(report, fh, indent=2, ensure_ascii=False)
        if not args.quiet:
            print(f"\n  Relatório JSON: {out_j}")

    return 0 if report["summary_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
