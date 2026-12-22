"""
Reconstrução de volume 3D a partir de série DICOM (TC de crânio - tumor).
Uso:
    python reconstruir_volume_3d.py
    python reconstruir_volume_3d.py --pasta "Computed Tomography (CT) of the Brain/files/tumor"
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pydicom
from skimage import measure
from scipy.ndimage import zoom


def carregar_serie_dicom(pasta: Path) -> tuple[np.ndarray, np.ndarray]:
    """Empilha cortes DICOM ordenados pela posição no eixo Z (ImagePositionPatient)."""
    arquivos = list(pasta.glob("*.dcm"))
    if not arquivos:
        raise FileNotFoundError(f"Nenhum arquivo .dcm em: {pasta}")

    def posicao_z(caminho: Path) -> float:
        ds = pydicom.dcmread(caminho, stop_before_pixels=True)
        if hasattr(ds, "ImagePositionPatient"):
            return float(ds.ImagePositionPatient[2])
        return float(pydicom.dcmread(caminho).InstanceNumber)

    arquivos.sort(key=posicao_z)

    cortes: list[np.ndarray] = []
    pixel_spacing = None
    slice_spacing = None

    for i, caminho in enumerate(arquivos):
        ds = pydicom.dcmread(caminho)
        img = ds.pixel_array.astype(np.float32)
        slope = float(getattr(ds, "RescaleSlope", 1))
        intercept = float(getattr(ds, "RescaleIntercept", 0))
        img = img * slope + intercept
        cortes.append(img)

        if pixel_spacing is None and hasattr(ds, "PixelSpacing"):
            pixel_spacing = np.array([float(ds.PixelSpacing[0]), float(ds.PixelSpacing[1])])

        if i > 0 and slice_spacing is None:
            z0 = float(pydicom.dcmread(arquivos[i - 1], stop_before_pixels=True).ImagePositionPatient[2])
            z1 = float(ds.ImagePositionPatient[2])
            slice_spacing = abs(z1 - z0)

    volume = np.stack(cortes, axis=0)

    if pixel_spacing is None:
        pixel_spacing = np.array([1.0, 1.0])
    if slice_spacing is None:
        slice_spacing = float(getattr(pydicom.dcmread(arquivos[0]), "SliceThickness", 1.0))

    # spacing: (z, y, x) em mm
    spacing = np.array([slice_spacing, pixel_spacing[0], pixel_spacing[1]], dtype=np.float64)
    return volume, spacing


def janela_hu(volume: np.ndarray, centro: float, largura: float) -> np.ndarray:
    """Aplica janela de intensidade (HU) e normaliza para [0, 1]."""
    vmin = centro - largura / 2
    vmax = centro + largura / 2
    recortado = np.clip(volume, vmin, vmax)
    return (recortado - vmin) / (vmax - vmin + 1e-8)


def salvar_resultados(
    volume: np.ndarray,
    spacing: np.ndarray,
    pasta_saida: Path,
    prefixo: str = "tumor",
) -> None:
    pasta_saida.mkdir(parents=True, exist_ok=True)
    np.save(pasta_saida / f"{prefixo}_volume.npy", volume)
    np.savez(
        pasta_saida / f"{prefixo}_volume.npz",
        volume=volume,
        spacing=spacing,
    )
    print(f"Volume salvo: shape={volume.shape}, spacing (mm) Z,Y,X = {spacing}")
    print(f"  -> {pasta_saida / f'{prefixo}_volume.npy'}")
    print(f"  -> {pasta_saida / f'{prefixo}_volume.npz'}")


def plotar_cortes_ortogonais(
    volume: np.ndarray, pasta_saida: Path, prefixo: str, spacing: np.ndarray
) -> None:
    """Axial, sagital e coronal no centro do volume (janela cerebral)."""
    vol_win = janela_hu(volume, centro=40, largura=80)
    z, y, x = vol_win.shape
    iz, iy, ix = z // 2, y // 2, x // 2
    sz, sy, sx = spacing  # mm: Z, Y, X

    fig, axes = plt.subplots(1, 3, figsize=(12, 4))
    axes[0].imshow(vol_win[iz], cmap="gray", aspect="equal")
    axes[0].set_title(f"Axial (z={iz})")
    axes[1].imshow(
        vol_win[:, iy, :], cmap="gray", aspect="auto",
        extent=[0, x * sx, z * sz, 0],
    )
    axes[1].set_title(f"Sagital (y={iy})")
    axes[2].imshow(
        vol_win[:, :, ix], cmap="gray", aspect="auto",
        extent=[0, y * sy, z * sz, 0],
    )
    axes[2].set_title(f"Coronal (x={ix})")
    for ax in axes:
        ax.axis("off")
    fig.suptitle("Cortes ortogonais — janela cerebral (WL=40, WW=80 HU)")
    fig.tight_layout()
    caminho = pasta_saida / f"{prefixo}_cortes_ortogonais.png"
    fig.savefig(caminho, dpi=150)
    plt.close(fig)
    print(f"  -> {caminho}")


def plotar_mip(volume: np.ndarray, pasta_saida: Path, prefixo: str) -> None:
    """Projeção de intensidade máxima ao longo do eixo Z."""
    vol_win = janela_hu(volume, centro=40, largura=80)
    mip = vol_win.max(axis=0)

    fig, ax = plt.subplots(figsize=(6, 6))
    ax.imshow(mip, cmap="gray")
    ax.set_title("MIP (máxima intensidade, eixo Z)")
    ax.axis("off")
    fig.tight_layout()
    caminho = pasta_saida / f"{prefixo}_mip.png"
    fig.savefig(caminho, dpi=150)
    plt.close(fig)
    print(f"  -> {caminho}")


def plotar_superficie_3d(
    volume: np.ndarray,
    spacing: np.ndarray,
    pasta_saida: Path,
    prefixo: str,
    nivel_hu: float = 200.0,
    fator_downsample: float = 2.0,
) -> None:
    """Isosuperfície 3D (marching cubes) — reduz resolução para acelerar."""
    fator = max(1.0, fator_downsample)
    if fator > 1:
        vol_red = zoom(volume, (1, 1 / fator, 1 / fator), order=1)
        sp_red = spacing * np.array([1, fator, fator])
    else:
        vol_red, sp_red = volume, spacing

    print(f"Marching cubes em {vol_red.shape} (nível {nivel_hu} HU)...", flush=True)
    try:
        verts, faces, _, _ = measure.marching_cubes(vol_red, level=nivel_hu, spacing=sp_red)
    except (ValueError, RuntimeError) as e:
        print(f"Superfície 3D ignorada: {e}", flush=True)
        return

    fig = plt.figure(figsize=(8, 8))
    ax = fig.add_subplot(111, projection="3d")
    ax.plot_trisurf(
        verts[:, 2], verts[:, 1], faces, verts[:, 0],
        color="0.75", linewidth=0, antialiased=True, alpha=0.9,
    )
    ax.set_title(f"Isosuperfície 3D ({nivel_hu} HU)")
    ax.set_xlabel("X (mm)")
    ax.set_ylabel("Y (mm)")
    ax.set_zlabel("Z (mm)")
    ax.view_init(elev=25, azim=-60)
    fig.tight_layout()
    caminho = pasta_saida / f"{prefixo}_superficie_3d.png"
    fig.savefig(caminho, dpi=120)
    plt.close(fig)
    print(f"  -> {caminho}", flush=True)


def main() -> None:
    raiz = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description="Reconstrói volume 3D a partir de DICOM.")
    parser.add_argument(
        "--pasta",
        type=Path,
        default=raiz / "Computed Tomography (CT) of the Brain" / "files" / "tumor",
        help="Pasta com arquivos .dcm",
    )
    parser.add_argument(
        "--saida",
        type=Path,
        default=raiz / "output",
        help="Pasta de saída",
    )
    parser.add_argument("--prefixo", default="tumor", help="Prefixo dos arquivos gerados")
    parser.add_argument(
        "--nivel-hu",
        type=float,
        default=200.0,
        help="Limiar HU para isosuperfície (osso ~200–400)",
    )
    parser.add_argument(
        "--sem-superficie",
        action="store_true",
        help="Pula isosuperfície 3D (mais rápido)",
    )
    args = parser.parse_args()

    print(f"Carregando: {args.pasta}", flush=True)
    volume, spacing = carregar_serie_dicom(args.pasta)
    print(f"Volume: {volume.shape[0]} cortes × {volume.shape[1]}×{volume.shape[2]} px", flush=True)
    print(f"HU: min={volume.min():.0f}, max={volume.max():.0f}", flush=True)

    salvar_resultados(volume, spacing, args.saida, args.prefixo)
    print("Gerando visualizações...", flush=True)
    plotar_cortes_ortogonais(volume, args.saida, args.prefixo, spacing)
    plotar_mip(volume, args.saida, args.prefixo)
    if not args.sem_superficie:
        plotar_superficie_3d(volume, spacing, args.saida, args.prefixo, args.nivel_hu)
    print("Concluído.", flush=True)


if __name__ == "__main__":
    main()
