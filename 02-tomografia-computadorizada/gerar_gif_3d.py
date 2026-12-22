"""
Gera GIF animado (rotação 3D) com aceleração GPU (VTK/PyVista).
Uso:
    python gerar_gif_3d.py
    python gerar_gif_3d.py --fundo branco
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pyvista as pv
from PIL import Image
from scipy.ndimage import zoom
from skimage import measure

from reconstruir_volume_3d import carregar_serie_dicom

pv.OFF_SCREEN = True

# Espaçamento físico da série original (DICOM)
SPACING_DICOM = np.array([2.0, 0.407, 0.407], dtype=np.float64)


def _reduzir_volume_gpu(
    volume: np.ndarray, fator: float
) -> np.ndarray:
    """Downsample no GPU (CuPy) se disponível; senão CPU."""
    if fator <= 1.0:
        return volume

    fatores = (1, 1 / fator, 1 / fator)
    try:
        import cupy as cp
        from cupyx.scipy.ndimage import zoom as cp_zoom

        vol_gpu = cp.asarray(volume, dtype=cp.float32)
        vol_red = cp_zoom(vol_gpu, fatores, order=1)
        return cp.asnumpy(vol_red)
    except ImportError:
        return zoom(volume, fatores, order=1)


def carregar_volume_jpg(pasta: Path) -> tuple[np.ndarray, np.ndarray]:
    """Empilha JPGs numerados (0.jpg, 1.jpg, ...) em volume 3D."""
    arquivos = sorted(pasta.glob("*.jpg"), key=lambda f: int(f.stem))
    if not arquivos:
        raise FileNotFoundError(f"Nenhum .jpg em: {pasta}")

    cortes = [np.array(Image.open(f).convert("L"), dtype=np.float32) for f in arquivos]
    volume = np.stack(cortes, axis=0)
    return volume, SPACING_DICOM.copy()


def carregar_volume(
    fonte: str,
    caminho_npz: Path | None,
    pasta_dicom: Path,
    pasta_jpg: Path,
) -> tuple[np.ndarray, np.ndarray]:
    if fonte == "jpg":
        return carregar_volume_jpg(pasta_jpg)
    if caminho_npz and caminho_npz.exists():
        data = np.load(caminho_npz)
        return data["volume"], data["spacing"]
    return carregar_serie_dicom(pasta_dicom)


def volume_para_imagedata(volume: np.ndarray, spacing: np.ndarray) -> pv.ImageData:
    """Converte volume (Z,Y,X) para ImageData VTK (eixos X,Y,Z)."""
    sz, sy, sx = spacing
    vol = np.transpose(volume.astype(np.float32), (2, 1, 0))  # X, Y, Z
    nx, ny, nz = vol.shape

    grid = pv.ImageData()
    grid.dimensions = (nx, ny, nz)
    grid.spacing = (sx, sy, sz)
    grid.origin = (-(nx * sx) / 2, -(ny * sy) / 2, -(nz * sz) / 2)
    grid.point_data["values"] = vol.ravel(order="F")
    return grid


def criar_mesh_cpu(
    volume: np.ndarray,
    spacing: np.ndarray,
    nivel: float,
    fator_downsample: float,
) -> pv.PolyData:
    fator = max(1.0, fator_downsample)
    if fator > 1:
        vol = zoom(volume, (1, 1 / fator, 1 / fator), order=1)
        sp = spacing * np.array([1, fator, fator])
    else:
        vol, sp = volume, spacing

    verts, faces, _, _ = measure.marching_cubes(vol, level=nivel, spacing=sp)
    verts = verts - verts.mean(axis=0)
    faces_vtk = np.hstack([np.full((faces.shape[0], 1), 3, dtype=np.int64), faces]).ravel()
    return pv.PolyData(verts, faces_vtk)


def _escolher_mapper(forcar_gpu: bool) -> str:
    if forcar_gpu:
        return "gpu"
    return "smart"


def gerar_gif_volume_gpu(
    grid: pv.ImageData,
    caminho: Path,
    n_frames: int,
    fps: float,
    tamanho: tuple[int, int],
    fundo: str,
    elev_graus: float,
    mapper: str,
    wl: float,
    ww: float,
) -> str:
    """Ray casting volumétrico na GPU (mapper='gpu')."""
    vmin, vmax = wl - ww / 2, wl + ww / 2

    plotter = pv.Plotter(off_screen=True, window_size=tamanho)
    plotter.set_background(fundo)

    actor = plotter.add_volume(
        grid,
        scalars="values",
        clim=[vmin, vmax],
        mapper=mapper,
        shade=True,
        diffuse=0.9,
        specular=0.3,
        specular_power=20,
        ambient=0.2,
        opacity="sigmoid_6",
        blending="composite",
        render=False,
    )

    mapper_usado = actor.GetMapper().GetClassName() if actor else "desconhecido"
    plotter.camera.elevation = elev_graus
    plotter.reset_camera()
    plotter.camera.zoom(1.2)

    caminho.parent.mkdir(parents=True, exist_ok=True)
    plotter.open_gif(str(caminho), fps=fps)

    passo_azim = 360.0 / n_frames
    for _ in range(n_frames):
        plotter.camera.azimuth = passo_azim
        plotter.render()
        plotter.write_frame()

    plotter.close()
    return mapper_usado


def gerar_gif_mesh(
    mesh: pv.PolyData,
    caminho: Path,
    n_frames: int,
    fps: float,
    tamanho: tuple[int, int],
    fundo: str,
    elev_graus: float,
) -> None:
    """Malha 3D — OpenGL usa GPU para rasterização."""
    plotter = pv.Plotter(off_screen=True, window_size=tamanho)
    plotter.set_background(fundo)
    plotter.add_mesh(
        mesh,
        color="#e8e8e8",
        smooth_shading=True,
        specular=0.4,
        specular_power=15,
        ambient=0.35,
        diffuse=0.7,
    )
    plotter.camera.elevation = elev_graus
    plotter.reset_camera()
    plotter.camera.zoom(1.15)

    caminho.parent.mkdir(parents=True, exist_ok=True)
    plotter.open_gif(str(caminho), fps=fps)

    passo_azim = 360.0 / n_frames
    for _ in range(n_frames):
        plotter.camera.azimuth = passo_azim
        plotter.write_frame()

    plotter.close()


def main() -> None:
    raiz = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description="GIF 3D rotativo (GPU) para PowerPoint.")
    parser.add_argument(
        "--fonte",
        choices=["jpg", "npz", "dicom"],
        default="jpg",
        help="jpg = cortes .jpg; npz/dicom = volume reconstruído",
    )
    parser.add_argument(
        "--pasta-jpg",
        type=Path,
        default=raiz / "Computed Tomography (CT) of the Brain" / "files" / "tumor",
        help="Pasta com arquivos .jpg numerados",
    )
    parser.add_argument("--volume", type=Path, default=raiz / "output" / "tumor_volume.npz")
    parser.add_argument(
        "--pasta-dicom",
        type=Path,
        default=raiz / "Computed Tomography (CT) of the Brain" / "files" / "tumor",
    )
    parser.add_argument("--saida", type=Path, default=raiz / "output")
    parser.add_argument("--prefixo", default="tumor")
    parser.add_argument(
        "--metodo",
        choices=["volume", "mesh"],
        default="mesh",
        help="mesh = isosuperfície rotativa (1ª abordagem); volume = ray casting GPU",
    )
    parser.add_argument(
        "--nivel",
        type=float,
        default=None,
        help="Limiar isosuperfície (HU para DICOM; 0–255 para JPG). Padrão: 180 ou 120",
    )
    parser.add_argument("--downsample", type=float, default=2.0, help="Reduz volume (GPU/CPU)")
    parser.add_argument("--wl", type=float, default=300.0, help="Window level (HU)")
    parser.add_argument("--ww", type=float, default=1500.0, help="Window width (HU)")
    parser.add_argument("--frames", type=int, default=36)
    parser.add_argument("--fps", type=float, default=10.0)
    parser.add_argument("--elev", type=float, default=20.0)
    parser.add_argument("--largura", type=int, default=960)
    parser.add_argument("--altura", type=int, default=720)
    parser.add_argument(
        "--fundo",
        choices=["escuro", "branco"],
        default="escuro",
    )
    parser.add_argument(
        "--sem-gpu",
        action="store_true",
        help="Usa mapper 'smart' em vez de forçar 'gpu'",
    )
    args = parser.parse_args()

    fundo = "#1a1a1a" if args.fundo == "escuro" else "white"
    if args.metodo == "volume" and not args.sem_gpu:
        sufixo = "_gpu"
    elif args.fonte == "jpg":
        sufixo = "_jpg"
    else:
        sufixo = ""
    caminho_gif = args.saida / f"{args.prefixo}_rotacao_3d{sufixo}.gif"
    mapper = _escolher_mapper(not args.sem_gpu)

    nivel = args.nivel if args.nivel is not None else (120.0 if args.fonte == "jpg" else 180.0)

    print(f"Carregando ({args.fonte})...", flush=True)
    volume, spacing = carregar_volume(args.fonte, args.volume, args.pasta_dicom, args.pasta_jpg)
    print(f"Volume: {volume.shape}, intensidade [{volume.min():.0f}, {volume.max():.0f}]", flush=True)

    if args.metodo == "volume" and args.downsample > 1:
        print(f"Reduzindo volume (fator {args.downsample})...", flush=True)
        volume = _reduzir_volume_gpu(volume, args.downsample)
        spacing = spacing * np.array([1, args.downsample, args.downsample])

    print(f"Renderizando GIF ({args.frames} frames, {args.largura}x{args.altura})...", flush=True)

    if args.metodo == "volume":
        grid = volume_para_imagedata(volume, spacing)
        print(f"Mapper VTK: {mapper} (ray casting volumétrico)", flush=True)
        nome_mapper = gerar_gif_volume_gpu(
            grid, caminho_gif, args.frames, args.fps,
            (args.largura, args.altura), fundo, args.elev,
            mapper, args.wl, args.ww,
        )
        print(f"Mapper efetivo: {nome_mapper}", flush=True)
    else:
        print(f"Mesh 3D (nível {nivel}) + rotação PyVista...", flush=True)
        mesh = criar_mesh_cpu(volume, spacing, nivel, args.downsample)
        gerar_gif_mesh(
            mesh, caminho_gif, args.frames, args.fps,
            (args.largura, args.altura), fundo, args.elev,
        )

    mb = caminho_gif.stat().st_size / (1024 * 1024)
    print(f"GIF: {caminho_gif} ({mb:.1f} MB)")
    print("PowerPoint: Inserir > Imagens > selecione o .gif")
    print("Concluído.", flush=True)


if __name__ == "__main__":
    main()
