# ECG Rhythm Analysis

## Overview

The script `scripts/analisar_ecg.py` compares two ECG traces labeled as sinus rhythm and atrial fibrillation. The flow filters the signals, detects R peaks, computes RR intervals and SDNN, and writes three figures.

The versioned results in `outputs/figures/` correspond to `--demo` mode, which generates synthetic signals. The folder `data/` also stores two 12-second MIT-BIH excerpts, and `outputs/physionet/` stores the figures from that real-recording run. These excerpts are didactic. They are not a clinical validation.

## Objectives

Compare a sinus-rhythm trace and an atrial-fibrillation trace by filtering, R-peak detection, RR intervals, SDNN, and spectrum.

## Engineering Approach

Surface ECG is the extracellular projection of cardiac electrical activity. In sinus rhythm, RR intervals tend to be regular. In atrial fibrillation, atrial activation is no longer organized and RR intervals become irregular.

The code implements:

1. Fourth-order Butterworth band-pass filter, default 0.5–40 Hz, with `filtfilt`
2. R-peak detection from derivative energy, a 30 ms moving average, a 300 ms minimum distance, and a robust threshold based on median and MAD
3. Peak refinement on the filtered ECG itself
4. RR intervals and sample SDNN (`ddof=1`)
5. FFT with a Hann window; the figure highlights the default 3–9 Hz band

The detector is a simplified member of the Pan-Tompkins family. There is no automatic atrial-fibrillation classifier. The comparison is visual and statistical.

## System Architecture

```mermaid
flowchart TD
    A[CSV or --demo] --> B[Estimate fs]
    B --> C[Band-pass 0.5-40 Hz]
    C --> D[R-peak detection]
    D --> E[RR and SDNN]
    C --> F[FFT with Hann]
    E --> G[01_sinais_tempo.png]
    E --> H[02_histograma_rr.png]
    F --> I[03_fft.png]
```

CSV input:

- `--signal-col` default: `ecg`
- `--time-col` optional; if absent, `--fs` is required

## Technologies and Components

- Python
- NumPy, Pandas, SciPy, Matplotlib (`requirements.txt`)

## Implementation

```
.
├── scripts/analisar_ecg.py
├── scripts/download_mitdb_excerpt.py
├── requirements.txt
├── data/
│   ├── mitdb_100_mlii_12s.csv
│   └── mitdb_201_mlii_12s.csv
├── outputs/figures/
└── outputs/physionet/
```

## Results

The figures below were generated with `python scripts/analisar_ecg.py --demo`. The generator uses `seed=42`, a duration of 12 s, and a default `fs` of 360 Hz. The metrics were recomputed from the same demo generator during the repository audit.

![Time-domain signals with R peaks](outputs/figures/01_sinais_tempo.png)

![RR histogram and SDNN](outputs/figures/02_histograma_rr.png)

![FFT spectrum with 3-9 Hz band](outputs/figures/03_fft.png)

| Metric | Synthetic sinus rhythm | Synthetic atrial fibrillation |
|---|---|---|
| fs | 360 Hz | 360 Hz |
| R peaks | 14 | 16 |
| Mean RR | 835.90 ms | 745.37 ms |
| Mean heart rate | 71.8 bpm | 80.5 bpm |
| SDNN | 6.94 ms | 410.50 ms |

The histogram shows the separation: the sinus trace concentrates RR near 830–840 ms; the atrial-fibrillation trace spreads out. In the spectrum, the synthetic atrial-fibrillation signal shows peaks in the 3–9 Hz band, consistent with the f-waves inserted by the generator (`4.2 Hz` and `6.0 Hz`).

These numbers describe the synthetic generator. They are not a clinical recording.

### PhysioNet MIT-BIH excerpts

A second run used 12-second MLII excerpts:

- record 100, annotated sinus rhythm at the start, with one atrial premature beat in the window
- record 201, annotated atrial fibrillation at the start

```powershell
python scripts/analisar_ecg.py --normal data/mitdb_100_mlii_12s.csv --afib data/mitdb_201_mlii_12s.csv --time-col time --signal-col ecg --fs 360 --out-dir outputs/physionet
```

![PhysioNet time-domain signals](outputs/physionet/01_sinais_tempo.png)

![PhysioNet RR histogram](outputs/physionet/02_histograma_rr.png)

![PhysioNet FFT](outputs/physionet/03_fft.png)

| Metric | Record 100 excerpt | Record 201 excerpt |
|---|---|---|
| fs | 360 Hz | 360 Hz |
| R peaks | 15 | 16 |
| Mean RR | 812.10 ms | 731.48 ms |
| Mean heart rate | 73.9 bpm | 82.0 bpm |
| SDNN | 71.82 ms | 113.93 ms |

The AF excerpt has a wider RR spread than the sinus excerpt. Twelve seconds is a short window, and the detector is not a clinical classifier.

Verified from the code and the demo run:

- filtering, R detection, RR, SDNN, and FFT
- three figures in `outputs/figures/` from `--demo`
- three figures in `outputs/physionet/` from the MIT-BIH excerpts
- much larger SDNN on the synthetic atrial-fibrillation trace than on the sinus trace

## How to Run / Reproduce

```powershell
pip install -r requirements.txt
```

Rebuild the PhysioNet CSV files if needed (`wfdb` is required only for this download step):

```powershell
pip install wfdb pandas
python scripts/download_mitdb_excerpt.py
```

Demonstration with synthetic signals:

```powershell
python scripts/analisar_ecg.py --demo
```

CSV with a time column:

```powershell
python scripts/analisar_ecg.py --normal data/seu_normal.csv --afib data/seu_fa.csv --time-col time --signal-col ecg
```

CSV without a time column:

```powershell
python scripts/analisar_ecg.py --normal data/normal.csv --afib data/fa.csv --signal-col II --fs 360
```

Useful parameters already implemented: `--window`, `--out-dir`, `--dpi`, `--low-hz`, `--high-hz`, `--fft-band-lo`, `--fft-band-hi`, `--demo-fs`.

## Limitations

- The PhysioNet files are 12-second excerpts, not full 30-minute records.
- The detector can fail on noisy ECG, tall T waves, or low amplitude.
- The 3–9 Hz band is a visual highlight; the script does not compute a spectral atrial-fibrillation index.
- Demo mode does not reproduce a complete P-QRS-T morphology; the QRS is a Gaussian pulse.
- The project is a signal-analysis comparison. It is not a diagnostic classifier.

## References

- PhysioNet MIT-BIH Arrhythmia Database: [https://physionet.org/content/mitdb/1.0.0/](https://physionet.org/content/mitdb/1.0.0/)
- Moody GB, Mark RG. The impact of the MIT-BIH Arrhythmia Database. IEEE Eng Med Biol. 2001;20(3):45-50.
- License of the MIT-BIH records: Open Data Commons Attribution License v1.0
- The `--demo` mode generates local synthetic data and does not use PhysioNet.
