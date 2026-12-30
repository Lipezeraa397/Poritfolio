# Microelectronics Experimental Characterization

## Overview

Three laboratory exercises:

1. graphite resistor deposited on cellulose
2. CMOS inverter on a breadboard
3. current-mirror family with a transistor array

The versioned material is photographic, plus a spreadsheet of current-mirror calculations. There is no PDF report in this folder. The numbers below come from the photographs, the spreadsheet, or, where indicated, visual reading of instrument displays. The procedure below is reconstructed from those files; it is not a substitute for the original lab handout.

## Objectives

Record and quantify three microelectronics experiments: graphite-film resistance, CMOS inverter behavior, and current-mirror topologies.

## Engineering Approach

Film resistance depends on sheet resistivity and the L/W ratio. Changing the probe spacing changes the measured resistance.

A CMOS inverter switches between logic levels, with propagation delay, gain in the transition region, and sensitivity to capacitive load. Cascading inverters adds delay; extra output capacitance changes rise and fall times.

Current mirrors copy a reference current. The simple mirror suffers from base-current error and the Early effect. Topologies with an auxiliary transistor, Wilson, and Widlar address those limits. The CTAT source uses the negative temperature coefficient of VBE.

## Technologies and Components

Instruments visible in the photographs:

- Minipa ET-2507A multimeter
- Politerm multimeters
- Tektronix TBS1052C / TBS1000C and TDS2002B oscilloscopes
- PQL-40 function generator, visible in the gate-test photograph
- breadboard and symmetric bench supply

The bench photographs show UTFPR identification. The inverter captures are dated 23 October 2025 on the oscilloscope; the current-mirror captures are dated 31 October 2025.

## Implementation

```mermaid
flowchart TD
    A[01 carbon resistor] --> D[Measure R versus geometry]
    B[02 CMOS inverter] --> E[Levels, delay, gain, and IR detector]
    C[03 current mirrors] --> F[Gain, Early, Wilson, Widlar, CTAT]
```

```
.
├── 01-resistor-carbono/
├── 02-inversor-cmos/
└── 03-espelhos-corrente/
    ├── CalculosQuestoes.xlsx
    └── assembly and oscilloscope photographs
```

## Results

### Carbon resistor

The graphite tape is measured with the multimeter. Readings visible in the photographs:

| Photograph | Display reading |
|---|---|
| `1.jpeg` | 4.469 kΩ, probes apart on the full tape |
| `2.jpeg` | 2.514 kΩ |
| `3.jpeg` | 3.693 kΩ |
| `4.jpeg` | 3.100 kΩ, probes close together |

These values show that resistance depends on the measured geometry. The photographs do not record the tape dimensions.

![Full-tape measurement](01-resistor-carbono/1.jpeg)

![Reading of 3.100 kΩ](01-resistor-carbono/4.jpeg)

### CMOS inverter

The assembly uses a 14-pin DIP IC, a function generator, and an oscilloscope. The IC marking was not readable enough in the photographs to confirm the commercial code.

Experiments recorded in the photographs:

- gate-level test with a PQL-40 function generator and three multimeters
- square wave of approximately 10 kHz
- inverters in series and in parallel
- inverter with a capacitor
- triangular or ramp input and inverter output, used to estimate gain
- 10 kHz sine input with square-wave output
- infrared detector and pulse train at the output

![Gate-test bench](02-inversor-cmos/1-TesteDasPortasInversoras.jpeg)

![IC assembled on the breadboard](02-inversor-cmos/2-CircuitoMontado.jpeg)

![Square wave near 10 kHz](02-inversor-cmos/4-OndasQuadrada10kHz.jpeg)

![Ramp input and inverter transition](02-inversor-cmos/8a-VariacaoDeTensaoDeEntrada-Vo1.jpeg)

![Infrared detector assembly](02-inversor-cmos/10a-CircuitioDetectorDeInfravermelho.jpeg)

![Detector output pulses](02-inversor-cmos/10b-OndaDeSaidaDoDetectorInfravermelho.jpeg)

On the gain captures, the oscilloscope records intervals on the order of 1.8 µs and 96 ns, and voltage changes from hundreds of millivolts to a few volts. The numerical gain was not recalculated in this documentation.

### Current mirrors

The spreadsheet sets `R0 = 50 kΩ`, `R1 = 10 kΩ`, `V0 = 5 V`, and `Vx = 2 V` at the start of the exercise. Measurements were taken with two ICs.

Results calculated in the spreadsheet:

| Experiment | Recorded result |
|---|---|
| Simple mirror, part A | gain ≈ 10.83 and 10.82; error ≈ 9.83% and 9.82% |
| Simple mirror, part B | very high gain; IR0 on the order of 0.13 µA and 0.067 µA |
| Simple mirror, part C | gain ≈ 1.13; error ≈ 13.3% |
| Base-current reduction | gain ≈ 1.018 and 0.981; error ≈ 1.76% and −1.91% |
| Wilson | gain ≈ 3.14 and 3.13; error ≈ 2.14% and 2.13% |
| Wilson with Vx = 20 V | gain ≈ 6.51 and 6.22; error ≈ 5.51% and 5.22% |
| Widlar | R2 = 47 kΩ; IR1 ≈ 4.3 µA |
| Heated Widlar | measured VBE 0.519 V; estimated ΔT 25.5 °C; Tfinal ≈ 30.9 °C |

Part B, with gains on the order of thousands, indicates a very small reference current or an unsuitable measurement condition. The spreadsheet value was kept as recorded.

![Simple current mirror](03-espelhos-corrente/Figura%202%20espelho%20simples.jpeg)

![Simple mirror with multiple outputs](03-espelhos-corrente/Figura%203%20espelho%20simples%20com%20multiplas%20saida.jpeg.jpeg)

![Base-current reduction](03-espelhos-corrente/Figura%204%20Espelho%20simples%20com%20reducao%20de%20corrente%20de%20base..jpeg)

![Wilson mirror](03-espelhos-corrente/Figura%205%20-%20Espelho%20de%20Wilson.jpeg)

![Widlar mirror](03-espelhos-corrente/Figura%206%20-%20Espelho%20de%20wildar.jpeg)

![CTAT current source](03-espelhos-corrente/Figura%207%20-%20Fonte%20de%20corrente%20CTAT.jpeg)

Part C of the spreadsheet records IR0 ≈ 86.5 µA, but the IC code is not written in the text files. Component identification needs confirmation by the author.

Verified:

- tape resistance changes with probe position
- the inverter was characterized with square wave, load, ramp, and an IR-detector application
- the spreadsheet quantifies gain and error for several mirror topologies
- base-current reduction and the Wilson mirror reduced error relative to the simple mirror of part C

## Procedure reconstructed from the files

1. Carbon resistor: deposit or place the graphite film and measure resistance with a multimeter at different probe spacings. The photographs record four readings between 2.514 kΩ and 4.469 kΩ. Tape length and width are not written on the photographs.
2. CMOS inverter: assemble the 14-pin DIP on a breadboard, drive it with the PQL-40 generator, and capture gate levels, a 10 kHz square wave, series and parallel cascades, capacitive load, ramp gain, sine-to-square conversion, and an infrared-detector pulse train.
3. Current mirrors: bias the transistor array with the spreadsheet values `R0 = 50 kΩ`, `R1 = 10 kΩ`, `V0 = 5 V`, then measure simple, base-current-compensated, Wilson, Widlar, and CTAT topologies. Part B of the simple mirror produced gains in the thousands and should be treated as an unsuitable measurement condition.

## How to Run / Reproduce

There is no software to execute. Photographs open in any image viewer. The spreadsheet opens in an `.xlsx` editor.

Repeating the experiments requires a breadboard, supply, multimeter, oscilloscope, generator, the inverter IC, the transistor array, the detector LDR or phototransistor, and the resistors listed in the spreadsheet.

## Limitations

- There is no original PDF lab report. The procedure above is reconstructed from photographs and the spreadsheet.
- Several conclusions depend on visual reading of displays.
- Commercial IC and phototransistor codes were not confirmed from the photographs.
- Part B of the simple mirror produced gains that are physically implausible for a 1:1 or 1:10 mirror.
- Missing readings, instrument uncertainty, and unrecorded setup details were not filled in.
