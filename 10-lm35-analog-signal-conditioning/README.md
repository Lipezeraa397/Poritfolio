# LM35 Analog Signal Conditioning

## Overview

This project conditions the voltage of an LM35 sensor with operational amplifiers. The folder contains the Simulink/Simscape model, the LTspice schematic, a MATLAB sweep script, the measurement spreadsheet, and a comparison plot generated from that spreadsheet.

## Objectives

Bring the LM35 sensor voltage into a conditioned range and compare theory, simulation, and bench measurements.

## Engineering Approach

The LM35 delivers 10 mV/°C. At 0 °C the output is 0 V; at 25 °C it is 0.25 V. A typical conditioner combines gain and offset:

```
Vout = m · Vsensor + b
```

`Modelos.asc` implements two chains on the same schematic:

1. subtractor with 10 kΩ and 100 kΩ resistors
2. instrumentation amplifier with 45 kΩ, 45 kΩ, and 10 kΩ, followed by another 10 kΩ stage

The sensor source is the parameter `VLM35`, swept from 0.240 V to 0.486 V in 0.01 V steps. A fixed 0.5 V reference is also present.

`Modelos.slx` is a Simscape model with operational amplifiers, voltage sensors, temperature sensors on resistors, and `VLM35` sources. Block names include `Tensão LM35`, `Tensão De Saida`, and measurements on R2, R4, R6, and R8.

## System Architecture

```mermaid
flowchart TD
    A[LM35 / VLM35] --> B[Subtractor 10k/100k]
    A --> C[Instrumentation amplifier]
    B --> D[Output voltage]
    C --> D
    D --> E[Comparison with the spreadsheet]
    F[Pratica4.m] --> G[Sweep R in Simulink]
```

`Pratica4.m` sweeps `R` from 900 Ω to 1100 Ω, calls `sim` on the model `Pratica4__Subtrator`, and plots the variable `corrente`. The `.slx` file present in the folder is named `Modelos.slx`, and the variable `corrente` does not appear in the inspected block names. The script is therefore not aligned with the versioned model without a manual adjustment.

## Technologies and Components

- LTspice: `Modelos.asc`
- Simulink / Simscape: `Modelos.slx`
- MATLAB: `Pratica4.m`
- Spreadsheet: `Relatorio4_1.xlsx`

## Implementation

```
.
├── Modelos.asc
├── Modelos.slx
├── Pratica4.m
├── Relatorio4_1.xlsx
├── requirements.txt
├── scripts/plot_comparison.py
└── outputs/lm35_comparison.png
```

## Results

Numerical results are in the spreadsheet. The figure below plots those stored values; it is not a new bench measurement.

![LM35 sensor and conditioner comparison](outputs/lm35_comparison.png)

Dotted vertical lines mark 32 °C and 37 °C, where the practical LM35 reading falls below the previous temperature point.

Bench measurements:

| Temperature (°C) | Practical LM35 (V) | Practical output (V) |
|---|---|---|
| 24 | 0.245 | −2.693 |
| 27 | 0.268 | −2.611 |
| 30 | 0.292 | −2.535 |
| 32 | 0.284 | −2.475 |
| 35 | 0.325 | −2.367 |
| 37 | 0.323 | −2.288 |
| 40 | 0.357 | −2.172 |
| 44 | 0.366 | −2.005 |
| 48 | 0.403 | −1.795 |
| 53 | 0.434 | −1.544 |
| 58 | 0.473 | −1.251 |
| 60 | 0.486 | −1.124 |

The spreadsheet also compares, for the same 12 points, tabulated sensor voltage, simulated sensor voltage, simulated conditioner output, and practical output. At 24 °C the simulated output is −2.55 V and the practical output is −2.693 V. At 60 °C the simulated output is −0.14 V and the practical output is −1.124 V.

A table of simulated resistor heating is also present. Final values remain essentially 25.15 °C, so the calculated heating is negligible at those points.

The practical output rises with temperature and remains negative across the measured range. The 12 spreadsheet points do not cover an output from −5 V to +5 V: at 60 °C the output is still −1.124 V.

Two points need experimental review: at 32 °C the LM35 measured 0.284 V, below the 30 °C point; at 37 °C it measured 0.323 V, below the 35 °C point.

Verified:

- two conditioning topologies in LTspice
- Simscape model with thermal measurement of resistors
- 12 bench points between 24 °C and 60 °C
- tabular comparison of simulation and practice

## How to Run / Reproduce

LTspice: open `Modelos.asc` and run the configured analysis (`.tran 10ms`, `.step param VLM35 0.240 0.486 0.01`).

Simulink: open `Modelos.slx` with Simscape Electrical and run the model.

MATLAB, after aligning the model name and output variable:

```matlab
Pratica4
```

As versioned, the script looks for `Pratica4__Subtrator` and the variable `corrente`. That model name does not match `Modelos.slx`.

To regenerate the comparison figure from the spreadsheet:

```powershell
pip install -r requirements.txt
python scripts/plot_comparison.py
```

`slprj` and `*_grt_rtw` folders are listed in `.gitignore` and are not part of this copy.

These run steps are taken from the files. They were not re-executed during documentation.

## Limitations

- The MATLAB script does not point to the `.slx` file present in the folder.
- There is no oscilloscope capture or assembly photograph.
- The measured output range does not cover −5 V to +5 V.
- The spreadsheet records nearly zero simulated heating, with no discussion in the file itself.
- Theoretical, simulated, and measured curves are stored as table columns. Simulated points are not labeled as measurements.
- `Pratica4.m` remains unaligned with `Modelos.slx`; the published figure comes from the spreadsheet, not from a new Simulink run.
