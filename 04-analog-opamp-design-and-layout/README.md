# Analog Op-Amp Design and Layout

## Overview

This project follows an operational-amplifier cycle: specification, LTspice simulation, a Simscape model with thermal sensing, MATLAB geometry sizing, and educational layout in KLayout.

Several maturity stages share the same folder. The drafts `Draft1.asc` through `Draft8.asc`, the schematic `ProjetoFInal.asc`, and the symbol `CircuitoFinalComoSimbolo.asc` are not the same circuit. For reading this repository, treat `SimulacaoLT/Draft7.asc` as the discrete reference schematic: it is the revision with a published figure, a differential pair, class-AB output, and a 33 pF Miller capacitor. The notes below still describe each group from the files themselves.

## Objectives

Specify, simulate, size, and generate an educational layout of a multi-stage operational amplifier.

## Engineering Approach

A practical op-amp is built from stages: bias, differential pair, voltage-gain stage, compensation, and output. Current mirrors raise load resistance and CMRR. Miller compensation moves the dominant pole. A class-AB output reduces crossover distortion with diodes or a VBE multiplier.

In the educational layout, the BJTs of the discrete schematic are redrawn as MOS devices. The KLayout scripts state this conversion explicitly.

`EspecificacaoAMPOP.txt` describes the intended architecture:

1. current reference with a Widlar source
2. Wilson mirror
3. input differential pair
4. gain stage / follower
5. class-AB output

The specification notes a 15 V supply and cites BC547. The same note records comparator, slew-rate, buffer, and closed-loop tests.

## Technologies and Components

| Tool | Files |
|---|---|
| LTspice | `SimulacaoLT/*.asc`, `*.cir`, `*.log`, `*.asy` |
| MATLAB | `CalculoValores.m`, `CalculoValoresTransistores.m`, `compare_current_mirrors.m` |
| Simulink / Simscape | `SimulacaoSimulink/Simulacao.slx` |
| KLayout / Python | `klayout-scripts/klayout_script.py`, `klayout-scripts/layout_circuito.py`, `layout-gds/Opamp1.txt`, `layout-gds/Opamp2.txt` |
| GDS | `layout-gds/opamp_full_with_AB.gds` |

## Implementation

### LTspice simulations

| File | Observed content |
|---|---|
| `ampop_discreto.cir` | BC547/BC557 op-amp as a buffer, ±10 V, Miller 10 pF, `.tran` |
| `Draft7.asc` | differential pair, load, class AB with 1N4148, Miller 33 pF, commented `.ac dec 200 1 10000` |
| `FinalFinal.asc` | several copies of a BC547B-only stage, ±10 V, `.tran 20ms` |
| `ProjetoFInal.asc` | large sheet with Widlar, Wilson, differential pairs, tests, and final stages; 15 V supply and also 10 V sections |
| `CircuitoFinalComoSimbolo.asc` | BC547B/BC557B circuit with C1 = 5 pF |
| `SimboloFinal.asy` | LTspice symbol |
| `Draft8.asc` | nearly empty sheet |

`ampop_discreto.log` records a fatal missing-node error. `FinalFinal.log` completed the operating point. `ProjetoFInal.log` completed after Gmin stepping and records nodes with fewer than two connections. `.raw` waveform files are not in the repository, so gain, GBW, and slew rate could not be extracted from waveforms.

### Simscape

`Simulacao.slx` contains NPN/PNP thermal transistors, capacitors whose parameter `c` is 5 with unit pF, sources named `DC 12V`, temperature sensors, and thermal resistors. It is an electrical-thermal model, distinct from the LTspice sheets.

### MATLAB sizing

`CalculoValores.m` uses example process parameters: `Cox = 4e-3 F/m²`, `Rsq_p = 120 Ω/□`, `Wmin = 1.2 µm`. It computes:

- R1 = 100 Ω, R2 = 360 Ω, R3 = 10 kΩ, Rbias = 20 kΩ, all p-diff
- Cdom2 = 5 pF, area 1250 µm², side 35.36 µm

`CalculoValoresTransistores.m` sizes Q1–Q14 from `Id = ½ μ Cox (W/L) Vov²`, with `Lmin = 0.6 µm`. The results are in `transistors_dimensions.csv`.

The script comment asks for replacement with real process values.

### KLayout layout

Two styles are present:

- `klayout-scripts/`: generic layers 1/0 to 8/0, example rules (poly 0.20 µm, metal 0.25 µm, contact 0.22 µm)
- `layout-gds/Opamp1.txt` and `Opamp2.txt`: educational SKY130-like mapping (`65/20`, `66/20`, `67/44`, `68/20`, `69/20`)

`Opamp1.txt` writes `opamp_full_with_AB.gds` and draws a Miller capacitor named `C1_33p`.

```
.
├── EspecificacaoAMPOP.txt
├── SimulacaoLT/
│   ├── Draft7.asc
│   ├── Draft7.png
│   └── ProjetoFInal.asc
├── SimulacaoSimulink/
├── layout-gds/
└── klayout-scripts/
```

The MathWorks examples `AudioPowerAmplifier/`, `ClassERFAmplifier/`, and `DifferentialPairAmplifier/` remain in the local working copy and are excluded from publication.

## Results

Discrete LTspice circuit exported from `Draft7.asc`: differential pair, load, class-AB output with 1N4148, and a 33 pF Miller capacitor.

![LTspice op-amp circuit](SimulacaoLT/Draft7.png)

Composition with schematic, colored layout, and transistor cells:

![Op-amp schematic and layout](SimulacaoLT/Layout.png)

MATLAB snapshot of resistor and capacitor layouts, Cdom2 = 5 pF (1250 µm²):

![Calculated resistor and capacitor layouts](SimulacaoSimulink/ic_layout_outputs/layout_snapshot.png)

The GDS file `layout-gds/opamp_full_with_AB.gds` exists and is binary. It was not opened in KLayout during the audit; `Layout.png` is the available visual evidence.

Verified:

- a multi-stage op-amp specification with Widlar and Wilson stages
- LTspice simulations in several revisions
- a Simscape model with thermal sensors
- MATLAB dimensions for R, C, and Q1–Q14
- KLayout scripts and a generated GDS

Not verified in this repository:

- open-loop gain, GBW, slew rate, offset, and CMRR from measured or simulated waveforms
- DRC/LVS of the GDS
- electrical equivalence between the discrete schematic and the MOS layout

## How to Run / Reproduce

LTspice:

1. Open `SimulacaoLT/Draft7.asc`, `ProjetoFInal.asc`, or `CircuitoFinalComoSimbolo.asc`.
2. Run the analysis indicated on the schematic (`.tran` or `.ac`).
3. Do not treat `ampop_discreto.cir` as a ready case: the log records missing nodes.

MATLAB, in `SimulacaoSimulink/`:

```matlab
CalculoValores
CalculoValoresTransistores
```

Simulink: open `SimulacaoSimulink/Simulacao.slx` with Simscape Electrical.

KLayout:

1. `File > Run Script` or Macro Development
2. Run `klayout-scripts/klayout_script.py` or paste `layout-gds/Opamp1.txt`
3. `Opamp1.txt` writes the GDS in the KLayout working directory

`klayout-scripts/README.md` also suggests `python layout_circuito.py`. That script imports `pya`, the KLayout API; running it directly in CPython outside KLayout is expected to fail.

## Limitations

- Several schematic revisions coexist. `Draft7.asc` is the discrete reference used for the published figure; it is not electrically proven equivalent to the MOS layout.
- Open-loop gain, GBW, and slew rate remain unextracted because `.raw` waveform files are not in the repository.
- MATLAB process parameters are labeled as examples.
- The educational layout converts BJTs to MOS devices.
- No fabrication, tape-out, or physical validation is documented.

## References

- KLayout documentation: [https://www.klayout.de/doc/](https://www.klayout.de/doc/)
