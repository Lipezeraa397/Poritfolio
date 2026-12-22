"""
Textos didáticos em português, gerados por regras a partir de métricas e resumos estatísticos.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd


def _fmt(x: float, nd: int = 4) -> str:
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "—"
    return f"{float(x):.{nd}f}"


def explain_from_summary_and_deep(
    summary_df: pd.DataFrame,
    deep_df: Optional[pd.DataFrame] = None,
    *,
    physiologic_high_s: float = 0.15,
) -> List[str]:
    """
    Gera lista de parágrafos curtos para estudantes.

    ``summary_df`` deve conter colunas ``tempo_ativacao``, ``is_outlier`` (opcional).
    ``deep_df`` — saída de ``deep_analysis.batch_deep_metrics_for_csv_dir`` (opcional).
    """
    lines: List[str] = []
    if summary_df is None or summary_df.empty:
        lines.append(
            "Ainda não há resumo de ativação por derivação. Execute o pipeline (`python run.py main`) "
            "ou escolha uma pasta com CSV (`tempo`, `sinal`)."
        )
        return lines

    vals = summary_df["tempo_ativacao"].to_numpy(dtype=np.float64)
    vals = vals[np.isfinite(vals)]
    if vals.size == 0:
        lines.append("Não foi possível calcular tempos de ativação válidos.")
        return lines

    mean_t = float(np.mean(vals))
    std_t = float(np.std(vals))
    med_t = float(np.median(vals))
    late = float(np.mean(vals > physiologic_high_s)) * 100.0

    lines.append(
        f"**Distribuição global dos tempos de ativação (QRS):** média {_fmt(mean_t, 6)} s, "
        f"mediana {_fmt(med_t, 6)} s, desvio padrão {_fmt(std_t, 6)} s (entre {vals.size} sinais). "
        "Valores muito dispersos podem indicar derivações ruidosas, baseline instável ou diferenças "
        "anatómicas/eletrofisiológicas entre leads."
    )
    if late > 15.0:
        lines.append(
            f"**Atenção:** cerca de {late:.0f}% dos sinais têm ativação estimada acima de {physiologic_high_s:.2f} s na janela usada. "
            "Revise unidades (segundos vs milissegundos), o limite do passa-banda (`ECGSIM_LOWPASS_HZ`) e se o segmento "
            "cortado corresponde realmente ao complexo QRS."
        )

    if "is_outlier" in summary_df.columns:
        n_out = int(summary_df["is_outlier"].sum())
        if n_out > 0:
            lines.append(
                f"**Outliers:** {n_out} ficheiro(s) marcado(s) por regra IQR ou faixa fisiológica. "
                "Compare a forma do QRS e a derivada nos gráficos; outliers frequentes sugerem artefatos ou "
                "um único lead com baixa qualidade."
            )

    if deep_df is not None and not deep_df.empty and "ok" in deep_df.columns:
        ok_df = deep_df.loc[deep_df["ok"].astype(bool)]
        if not ok_df.empty and "delta_argmax_argmin_s" in ok_df.columns:
            d = ok_df["delta_argmax_argmin_s"].to_numpy(dtype=np.float64)
            d = d[np.isfinite(d)]
            if d.size > 0:
                p95 = float(np.percentile(d, 95))
                lines.append(
                    f"**Métodos de detecção:** a diferença entre `argmax(|ds/dt|)` e `argmin(ds/dt)` "
                    f"tem p95 de {_fmt(p95, 6)} s entre ficheiros. Diferenças grandes costumam aparecer com "
                    "sinais ruidosos ou QRS bifásico; use a comparação no dashboard para inspecionar caso a caso."
                )
        if "q_rms" in ok_df.columns and "q_baseline_drift_est" in ok_df.columns:
            med_rms = float(np.median(ok_df["q_rms"].to_numpy(dtype=np.float64)))
            med_drift = float(np.median(ok_df["q_baseline_drift_est"].to_numpy(dtype=np.float64)))
            lines.append(
                f"**Amplitude e baseline (proxy):** RMS mediano {_fmt(med_rms, 6)}; desvio em torno da tendência linear "
                f"(baseline) mediano {_fmt(med_drift, 6)}. RMS muito baixo pode indicar escala errada; drift alto sugere "
                "remover tendência ou rever filtros."
            )

    lines.append(
        "**Como interpretar:** o tempo de ativação aqui é um marcador automático na janela QRS, útil para "
        "comparar derivações entre si e com o simulador. Não substitui leitura clínica; use-o para aprender "
        "efeitos de filtro, ruído e morfologia do QRS no ECGsim."
    )
    return lines


def checklist_from_flags(flags: Dict[str, Any]) -> List[str]:
    """Lista markdown a partir de sinalizadores ``export_flags`` / metadados."""
    if not flags:
        return ["Sem dados de checklist."]
    items: List[str] = []
    if flags.get("minimal_export"):
        items.append("Export mínimo ECGsim 3.x presente (`model/`, `ecgs/`, `user.source`, `.refECG`).")
    else:
        items.append("Export mínimo incompleto — o pipeline completo pode falhar até exportar de novo.")
    if flags.get("has_ventricle_tri"):
        items.append("Malha `model/ventricle.tri` válida — geometria e visualização 3D disponíveis.")
    else:
        items.append("Malha ventricular canónica ausente ou inválida — análise TMP/espacial pode ficar limitada.")
    if flags.get("has_aligned_mat"):
        items.append("Ficheiro `analysis_export/ecgsim_aligned.mat` encontrado — análise TMP vs ECG possível.")
    else:
        items.append("Sem `ecgsim_aligned.mat` — execute export MATLAB ou `python run.py matlab-export` após configurar o caso.")
    return [f"- {x}" for x in items]
