# CT Medical Image Reconstruction

## Overview

This folder contains Python code for 3D reconstruction from a DICOM series, with volume export, orthogonal slices, maximum-intensity projection (MIP), and an isosurface.

The DICOM series used to generate the figures in `output/` is not versioned. Without the `.dcm` files, the reconstruction scripts cannot reproduce those figures. The published PNG files are derived views for documentation. They are not a diagnostic study.

## Objectives

Read a CT DICOM series, convert pixels to Hounsfield units, reconstruct the volume, and generate slices, MIP, an isosurface, and optionally a 3D rotation GIF.

## Engineering Approach

Each CT DICOM slice stores pixels that require `RescaleSlope` and `RescaleIntercept` to reach the Hounsfield scale. Stacking follows `ImagePositionPatient` on the Z axis, or `InstanceNumber` when position is absent.

`reconstruir_volume_3d.py` applies a brain window of `WL = 40 HU` and `WW = 80 HU` on the slices and the MIP. The isosurface uses marching cubes at a default level of 200 HU after reducing XY resolution.

`gerar_gif_3d.py` builds a rotation GIF with PyVista from numbered JPG files, a reconstructed `.npz`, or the DICOM series. The GIF is not in this repository; `.gif` is listed in `.gitignore`.

The script comments describe the intended input as a brain CT series. The default path name includes `tumor`, and the generated files use the prefix `tumor`. The 200 HU isosurface is a bone-level surface, not a segmented tumor mesh.

## System Architecture

```mermaid
flowchart LR
    A[DICOM series .dcm] --> B[Sort by Z position]
    B --> C[HU = pixel * slope + intercept]
    C --> D[volume .npy / .npz]
    C --> E[Axial, sagittal, coronal slices]
    C --> F[MIP along Z]
    C --> G[Marching cubes at 200 HU]
    D --> H[gerar_gif_3d.py]
    G --> H
```

| Stage | Files |
|---|---|
| Input expected by the code | folder with `.dcm`, passed with `--pasta`; there is no default series in this repository |
| Processing | `reconstruir_volume_3d.py`, `gerar_gif_3d.py` |
| Local output | `output/tumor_cortes_ortogonais.png`, `output/tumor_mip.png`, `output/tumor_superficie_3d.png` |

Reconstruction requires `--pasta`. The original DICOM series is not published.

## Technologies and Components

| Item | Evidence |
|---|---|
| Python | `reconstruir_volume_3d.py`, `gerar_gif_3d.py` |
| pydicom | `.dcm` series reading |
| NumPy, SciPy | volume handling, `zoom` |
| scikit-image | `marching_cubes` |
| Matplotlib | slices, MIP, and surface plots |
| PyVista / VTK | 3D GIF |
| Pillow, imageio | JPG reading and declared dependencies |
| CuPy | optional path in `gerar_gif_3d.py` |

`requirements.txt`:

```
pydicom>=2.4
numpy>=1.24
matplotlib>=3.7
scikit-image>=0.21
scipy>=1.10
imageio>=2.31
pillow>=10.0
pyvista>=0.43
```

CuPy is not listed in `requirements.txt`.

## Implementation

```
.
├── reconstruir_volume_3d.py
├── gerar_gif_3d.py
└── requirements.txt
```

The COVID-19 classification folder and illustrative MRI and scanner images remain in the local working copy and stay excluded from publication. The three derived PNG figures in `output/` are published.

## Results

The code implements DICOM-to-HU conversion, sorting by patient position, a 40/80 HU window, axial MIP, and a 200 HU isosurface.

The published figures show axial `z = 42`, sagittal `y = 256`, and coronal `x = 256`. That implies a volume with at least 85 slices and 512 pixels on the Y and X axes. The corresponding `.npy` file is not versioned, so the full shape could not be re-read.

![Orthogonal slices with a brain window](output/tumor_cortes_ortogonais.png)

![Maximum-intensity projection along Z](output/tumor_mip.png)

![Isosurface at 200 HU](output/tumor_superficie_3d.png)

The MIP image is nearly saturated after the 40/80 HU window. The isosurface at 200 HU shows a skull surface, not a segmented tumor mesh.

## How to Run / Reproduce

```bash
pip install -r requirements.txt
```

Reconstruction, providing the real DICOM folder:

```bash
python reconstruir_volume_3d.py --pasta "path/to/dicom"
```

Options present in the script:

```bash
python reconstruir_volume_3d.py --pasta "path/to/dicom" --saida output --prefixo tumor --nivel-hu 200
python reconstruir_volume_3d.py --pasta "path/to/dicom" --sem-superficie
```

3D GIF, after `output/tumor_volume.npz` exists:

```bash
python gerar_gif_3d.py --fonte npz --volume output/tumor_volume.npz
python gerar_gif_3d.py --fonte dicom --pasta-dicom "path/to/dicom"
python gerar_gif_3d.py --fundo branco
```

The default of `gerar_gif_3d.py` is `--fonte jpg`. That JPG folder is not in the repository.

These commands are the ones defined by the scripts. Reconstruction was not re-executed during documentation because the DICOM series is absent. Only data that the owner is authorized to share should be used.

## Limitations

- The DICOM series, `.npy`/`.npz` volumes, and GIFs are not in the repository.
- `--pasta` is required because the original series is not published.
- No PDF or DOCX report is versioned in this folder.
- No classification training script is present, even though a local ignored folder contains COVID-19 classification figures.
- Identifiable patient data must not be added to the repository.
- No diagnostic claim is supported by the published files.

## References

No external bibliographic sources are recorded in the project files.
