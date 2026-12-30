# LDR-Based Relay Control

## Overview

This circuit drives a relay from illumination measured by an LDR. The folder contains the LTspice simulation, the KiCad project, a custom relay footprint, a prototype photograph, exported schematic/PCB figures, a BOM taken from the KiCad schematic, and a note on fabrication problems.

## Objectives

Design, simulate, fabricate, and characterize a light-sensitive relay circuit using an LDR, LTspice, and KiCad.

## Engineering Approach

The implemented circuit uses an LDR divider, a differential pair that compares the sensor voltage with a threshold, a relay-drive stage, and coil protection. The KiCad schematic and the LTspice netlist should be read as the group implementation; values and reference designators can differ.

```mermaid
flowchart LR
    A[LDR] --> B[Differential pair]
    C[Adjustable threshold] --> B
    B --> D[Schmitt / driver]
    D --> E[Relay coil]
    E --> F[Contacts: lamp and load]
```

`Circuito.asc` sweeps the LDR with `.step dec param R 10 1Meg 1000` and models the relay as a switch `SW(Ron=0.5 Roff=1Meg Vt=.5 Vh=.2)`. The simulation supply is 12 V. The LTspice diodes are 1N4007. Transistors are BC547B and BC557B.

`Draft1.asc` is a different circuit: resistive dividers and a 10 V source. It is not the relay simulation.

## Technologies and Components

| Item | Evidence |
|---|---|
| LTspice | `PlacaPedrao/Circuito.asc`, `PlacaPedrao/Draft1.asc` |
| KiCad 9 | `.kicad_pro`, `.kicad_sch`, `.kicad_pcb` |
| Custom footprint | `FootLip.pretty/Relay_Pedrao.kicad_mod` |
| KiCad components | BC547, BC557, LDR03, LED, 1N4148WT, Fujitsu FTR-LYCA005x relay |
| LTspice components | BC547B, BC557B, 1N4007, parameterized LDR, `relay` switch |

The photographed board uses axial diodes and a blue relay.

## Implementation

```
.
├── RelêCima.jpeg
├── Problema relê.txt
├── docs/
│   ├── schematic.pdf
│   ├── schematic.svg
│   ├── pcb-top.svg
│   ├── pcb-3d.png
│   ├── bom.csv
│   └── drc-report.txt
└── PlacaPedrao/
    ├── PlacaPedrao.kicad_pro
    ├── PlacaPedrao.kicad_sch
    ├── PlacaPedrao.kicad_pcb
    ├── Circuito.asc
    ├── Draft1.asc
    └── FootLip.pretty/Relay_Pedrao.kicad_mod
```

Photographs of the course handout remain in the local working copy and are excluded from publication.

## Results

Assembled prototype, top view. The LDR is on the left, the relay is on the right, and extra jumper wires are visible on the board.

![Assembled relay board](Rel%C3%AACima.jpeg)

The KiCad PCB has a rectangular outline of 50 mm × 50 mm (`Edge.Cuts` from 94.4, 65.5 to 144.4, 115.5). The transistor footprints are `TO-92_Inline`, which matches the fabrication note.

There is no photograph of the solder side in this repository.

![KiCad schematic](docs/schematic.svg)

![KiCad PCB top view](docs/pcb-top.svg)

![KiCad 3D render](docs/pcb-3d.png)

The BOM in `docs/bom.csv` lists the schematic values as stored in KiCad. Eight resistors still have the generic value `R`. The DRC report records 7 warnings and 0 unconnected pads; the warnings are silkscreen, local footprint library, and footprint mismatch items.

Verified:

- complete KiCad project with a local relay footprint
- exported schematic, PCB views, BOM, and DRC report
- LTspice simulation with LDR sweep
- soldered prototype
- explicit record of layout, footprint, and soldering failures

Problems recorded in `Problema relê.txt`:

1. component placement was unsuitable for soldering
2. transistor footprint used in-line leads instead of the triangular pattern
3. the soldering iron was too hot; rework lifted traces

## How to Run / Reproduce

KiCad 9:

```
PlacaPedrao/PlacaPedrao.kicad_pro
```

LTspice:

```
PlacaPedrao/Circuito.asc
```

`.raw` files are not versioned. The simulation must be re-run to obtain waveforms.

## Limitations

- KiCad resistors keep the generic value `R`.
- No measurements of switching threshold, hysteresis, or coil current are stored.
- `Draft1.asc` does not simulate the relay circuit.
- Simulation and PCB component references are not identical: LTspice uses 1N4007, KiCad uses 1N4148WT.
- Relay switching is shown by an assembled board photograph. A dedicated test record of the switching event is not present.
