# Educational op-amp layout for KLayout

This folder contains Python scripts that generate an educational operational-amplifier layout for KLayout.

## Files

- `layout_circuito.py`: object-oriented layout generator
- `klayout_script.py`: shorter script intended to run directly in KLayout

## Requirements

- KLayout with Python/PyCell support
- Python 3.x

## How to use

### Method 1: run the script in KLayout

1. Open KLayout.
2. Use **Tools > Macros > Development > Macro Development IDE**, or **File > Run Script...**.
3. Load `klayout_script.py`.
4. Run the script.

### Method 2: full Python script

`layout_circuito.py` imports `pya`, the KLayout Python API. Direct execution in CPython outside KLayout is expected to fail. The intended path is to run or import the script inside KLayout:

```python
exec(open('layout_circuito.py').read())
```

## Circuit structure described by this README

The layout notes describe a three-stage operational amplifier:

### Input stage (differential)

- Differential pair: Q76, Q77 (NMOS)
- Current source: Q73 (NMOS)
- Current mirror: Q74, Q75 (PMOS)
- Bias transistor: Q72 (NMOS)
- Resistors: R31 (400k), R32 (10k), R33 (10k)

### Output stage (class AB)

- NMOS transistor: Q64
- PMOS transistor: Q71
- Resistors: R28 (4.7k), R30 (4.7k)
- Diodes: D1, D2 (1N4148)

### Compensation

- Capacitor C3 (33 pF)

These MOS device names belong to the educational layout. They are not the BJT reference designators of `SimulacaoLT/Draft7.asc`.

## Layout layers

| Layer | Number | Type | Description |
|---|---|---|---|
| Poly | 1/0 | Polysilicon | Transistor gates and resistors |
| Active | 2/0 | Active diffusion | Source/drain regions |
| N+ | 3/0 | Implant | N+ implant |
| P+ | 4/0 | Implant | P+ implant |
| Contact | 5/0 | Contact | Contact vias |
| Metal1 | 6/0 | Metal 1 | First metal layer |
| Metal2 | 7/0 | Metal 2 | Second metal layer |
| Via | 8/0 | Via | Metal1 to Metal2 connection |

## Technology parameters

Default values, in micrometers:

- Minimum polysilicon width: 0.2 μm
- Minimum metal width: 0.25 μm
- Contact size: 0.22 μm
- Contact enclosure: 0.05 μm
- NMOS channel length: 0.5 μm
- PMOS channel length: 0.5 μm

These values are example rules. They must be adjusted to the design rules of the intended process.

## Notes

- This layout is a simplified educational representation.
- Fabrication would require DRC, LVS, mask alignment, and density checks. None of those checks is stored in this repository.
- The original discrete BJTs (BC547B, BC557B) are converted to MOSFETs in the IC layout.

## References

- KLayout documentation: [https://www.klayout.de/doc/](https://www.klayout.de/doc/)
- KLayout Python API: [https://www.klayout.de/doc/manual/python_api.html](https://www.klayout.de/doc/manual/python_api.html)
