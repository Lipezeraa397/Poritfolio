# BJT Temperature Sensor and Readout

## Overview

This is a mixed-signal thermometer design: temperature is taken from the base-emitter junction of a transistor, conditioned by operational amplifiers, and intended for display by an ICL7107 converter with 3½-digit displays.

The folder contains the LTspice simulation, the resistor spreadsheet, the KiCad project, the simulation log, and exported schematic/PCB figures. There is no photograph of an assembled board or of a working display.

## Objectives

Condition the VBE voltage of a sensing transistor and present it as temperature on an ICL7107 converter.

## Engineering Approach

The VBE of a BJT at approximately constant current varies with temperature, around −2 mV/°C. The ICL7107, in the classic 200 mV full-scale configuration, needs a signal that has already been scaled. The circuit therefore needs to:

1. bias the sensing transistor
2. attenuate or shift VBE
3. apply gain
4. compensate offset so that the reading corresponds to temperature

The spreadsheet `ValoresDosResistores.xlsx` documents that reasoning with numbers. The LTspice simulation implements the chain with OP07, 1N750 zeners, and a 2N2222 transistor. KiCad uses OP07, BC107, BZV55B4V7 zeners, ICL7107CPL, HDSP-7501 displays, and L7805/L7905 regulators.

Differences among spreadsheet, LTspice, and KiCad are listed under Results.

## System Architecture

```mermaid
flowchart LR
    A[VBE sensor] --> B[Zener bias]
    B --> C[Divider / attenuation]
    C --> D[OP07 gain]
    E[Vcomp with potentiometer] --> D
    D --> F[ICL7107]
    F --> G[HDSP-7501 displays]
    H[L7805 / L7905] --> F
```

`ProjetoFinal.asc` contains two commented sections: calculation of R1 and R2, and extraction of VBE. The analysis is `.tran 10` with `.step temp 27 37 1`.

Simulation values:

| Ref. | Value |
|---|---|
| R1 | 978 Ω |
| R2 | 9240 Ω |
| R3 | 14.7 kΩ |
| R4 | 4.9 kΩ |
| R5 | 10 kΩ |
| R6 | 10 kΩ |
| R7 | 470 Ω |
| R8 | 1 kΩ |
| R9 | 8.2 kΩ |
| R10 | 4.55 kΩ |
| Supplies | ±10 V |
| Sensor | 2N2222 |
| Op-amps | OP07 |
| Zeners | 1N750 |

## Technologies and Components

- LTspice 24.0.9, according to `ProjetoFinal.log`
- KiCad 9.0, according to the `.kicad_*` files
- Spreadsheet of resistor calculations

## Implementation

```
.
├── ProjetoFinal.asc
├── ProjetoFinal.log
├── ValoresDosResistores.xlsx
├── docs/
│   ├── schematic.pdf
│   ├── schematic.svg
│   ├── pcb-top.svg
│   ├── pcb-3d.png
│   ├── bom.csv
│   └── drc-report.txt
└── ProjetoFinal/
    ├── ProjetoFinal.kicad_pro
    ├── ProjetoFinal.kicad_sch
    └── ProjetoFinal.kicad_pcb
```

## Results

There is no photograph of a fabricated board. The KiCad exports below show the current design files.

![KiCad schematic](docs/schematic.svg)

![KiCad PCB top view](docs/pcb-top.svg)

![KiCad 3D render](docs/pcb-3d.png)

The BOM in `docs/bom.csv` keeps generic values `R` and `C` where the schematic does not store a numeric value. DRC reports a malformed outline because `Edge.Cuts` has no board edge, plus additional silkscreen and connectivity warnings.

The simulation log shows:

- LTspice 24.0.9
- initial operating-point failure, then success by source stepping after Gmin stepping failed
- temperature sweep from 27 °C to 37 °C
- total time of 3.066 s

`.raw` waveforms were not versioned, so VBE and the output voltage at each temperature could not be read here.

Spreadsheet `ValoresDosResistores.xlsx`:

| Item | Function | Value |
|---|---|---|
| R1 | bias a 4.7 V zener | 978.18 Ω |
| R2 | 0.5 mA constant current | 9240 Ω |
| R5 | inverter resistor | 10 kΩ |
| R6 | gain of 2 with R5 | 20 kΩ |
| R4 | fixed part of the Vcomp divider | 4.4 kΩ |
| POT1 | Vcomp adjustment (−288.79 mV) | 5 kΩ |
| POT1 as divider | approximation | 14.7 kΩ and 4.9 kΩ |

Observed differences:

- the spreadsheet sets R6 = 20 kΩ for a gain of 2; LTspice uses R6 = 10 kΩ
- LTspice uses 2N2222 and 1N750; KiCad uses BC107 and BZV55B4V7
- KiCad schematic resistors keep the generic value `R`
- the PCB thickness is 1.6 mm with F.Cu/B.Cu layers, but no `Edge.Cuts` outline was found; a 60 mm × 63 mm rectangle exists only on `F.SilkS`
- KiCad DRC reports 155 violations, including the missing board outline
- there is no photographic evidence of fabrication or thermal characterization of the board

## How to Run / Reproduce

LTspice: open `ProjetoFinal.asc` and run the configured transient analysis.

KiCad 9: open `ProjetoFinal/ProjetoFinal.kicad_pro`.

The spreadsheet opens in any `.xlsx` editor.

## Limitations

- Simulation, spreadsheet, and PCB are not fully aligned.
- No assembled hardware evidence is stored.
- Temperature range, accuracy, calibration, and linearity figures are not claimed.
- The KiCad board outline is incomplete for fabrication.
