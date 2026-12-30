#!/usr/bin/env python3
"""Download 12 s MIT-BIH excerpts and write CSV files used by analisar_ecg.py.

Records:
- 100: sinus rhythm in the first 12 s, with one atrial premature beat
- 201: atrial fibrillation annotation at the start of the record

Source: Moody GB, Mark RG. The impact of the MIT-BIH Arrhythmia Database.
IEEE Eng Med Biol 20(3):45-50 (May-June 2001). PhysioNet MIT-BIH Arrhythmia
Database, ODC Attribution License 1.0.
"""

from __future__ import annotations

import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
import wfdb

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "mitdb_raw"
OUT = ROOT / "data"
BASE = "https://physionet.org/files/mitdb/1.0.0/"
EXCERPTS = (
    ("100", "mitdb_100_mlii_12s.csv"),
    ("201", "mitdb_201_mlii_12s.csv"),
)


def download_record(record: str) -> Path:
    RAW.mkdir(parents=True, exist_ok=True)
    for ext in (".hea", ".dat", ".atr"):
        dest = RAW / f"{record}{ext}"
        if not dest.exists():
            urllib.request.urlretrieve(BASE + record + ext, dest)
    return RAW / record


def write_csv(record_path: Path, csv_name: str) -> None:
    rec = wfdb.rdrecord(str(record_path), sampfrom=0, sampto=12 * 360, channels=[0])
    signal = rec.p_signal[:, 0]
    time_s = np.arange(len(signal)) / float(rec.fs)
    OUT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame({"time": time_s, "ecg": signal}).to_csv(OUT / csv_name, index=False)
    print(f"Wrote {OUT / csv_name} ({len(signal)} samples at {rec.fs} Hz)")


def main() -> None:
    for record, csv_name in EXCERPTS:
        write_csv(download_record(record), csv_name)


if __name__ == "__main__":
    main()
