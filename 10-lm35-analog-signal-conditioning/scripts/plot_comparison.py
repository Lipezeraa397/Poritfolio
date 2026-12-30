#!/usr/bin/env python3
"""Plot tabulated, simulated, and practical LM35 conditioning curves.

Reads Relatorio4_1.xlsx from the project folder and writes
outputs/lm35_comparison.png. Values are taken from the spreadsheet;
they are not remeasured here.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import openpyxl

ROOT = Path(__file__).resolve().parents[1]
XLSX = ROOT / "Relatorio4_1.xlsx"
OUT = ROOT / "outputs" / "lm35_comparison.png"
REVIEW_TEMPS = {32, 37}


def load_rows() -> list[dict[str, float]]:
    workbook = openpyxl.load_workbook(XLSX, data_only=True)
    sheet = workbook.active
    rows: list[dict[str, float]] = []
    for excel_row in sheet.iter_rows(min_row=20, max_row=31, values_only=True):
        if excel_row[1] is None:
            continue
        rows.append(
            {
                "temp_c": float(excel_row[1]),
                "sensor_table_v": float(excel_row[2]),
                "sensor_sim_v": float(excel_row[3]),
                "sensor_prac_v": float(excel_row[4]),
                "cond_sim_v": float(excel_row[5]),
                "cond_prac_v": float(excel_row[6]),
            }
        )
    if len(rows) != 12:
        raise RuntimeError(f"Expected 12 comparison rows, found {len(rows)}")
    return rows


def main() -> None:
    rows = load_rows()
    temp = [row["temp_c"] for row in rows]
    fig, axes = plt.subplots(2, 1, figsize=(8.5, 8.0), sharex=True)

    axes[0].plot(temp, [row["sensor_table_v"] for row in rows], "o-", label="Sensor, tabulated")
    axes[0].plot(temp, [row["sensor_sim_v"] for row in rows], "s--", label="Sensor, simulated")
    axes[0].plot(temp, [row["sensor_prac_v"] for row in rows], "d-", label="Sensor, practical")
    axes[0].set_ylabel("Sensor voltage (V)")
    axes[0].set_title("LM35 sensor voltage versus temperature")
    axes[0].grid(True, alpha=0.3)
    axes[0].legend()

    axes[1].plot(temp, [row["cond_sim_v"] for row in rows], "s--", label="Conditioner, simulated")
    axes[1].plot(temp, [row["cond_prac_v"] for row in rows], "d-", label="Conditioner, practical")
    axes[1].set_xlabel("Temperature (°C)")
    axes[1].set_ylabel("Conditioner output (V)")
    axes[1].set_title("Conditioner output versus temperature")
    axes[1].grid(True, alpha=0.3)
    axes[1].legend()

    for axis in axes:
        for temp_c in REVIEW_TEMPS:
            axis.axvline(temp_c, color="0.5", linestyle=":", linewidth=1)

    fig.tight_layout()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, dpi=150)
    plt.close(fig)
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
