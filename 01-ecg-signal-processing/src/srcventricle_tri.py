"""
Localização e validação de ventricle.tri (malha MBF do ECGsim) e critério de
export mínimo **ECGsim 3.0.1** (e 3.x em geral) para o pipeline Python/MATLAB.

O pipeline aceita export **sem** model/ventricle.tri desde que existam pastas
model/ e ecgs/, pelo menos um ecgs/*.refECG e ventricular_beats/beat1/user.source
(TMP exportado). Nesse caso endoVER no .mat alinhado fica a zeros; com
ventricle.tri, readECGsim.m preenche geometria e endoVER.

Variáveis de ambiente:
  ECGSIM_MODEL_DIR — diretório que contém ventricle.tri, ou caminho absoluto
                     para o próprio ficheiro ventricle.tri.
  ECGSIM_VENTRICLE_TRI_FALLBACK — lista separada por vírgulas de nomes .tri em
                     model/ (ex.: heart.tri) usados quando ventricle.tri falta.
                     Valor por omissão: heart.tri. O MATLAB readECGsim usa a mesma regra.
  ECGSIM_VENTRICLE_MESH_ALT — ficheiro .obj ou .ply apenas para visualização
                              experimental (não substitui ventricle.tri no pipeline).

Fallback adicional:
  Se não houver .tri válido no export do caso/model, a rotina tenta também
  `Geometric Files/` na raiz do projeto (e `GeometricFiles/`).
"""

from __future__ import annotations

import os
import struct
import sys
from typing import Any, Dict, Iterator, List, Optional, Tuple

MBF_TRI_MAGIC = b";;mbftri"
# Limites de sanidade (evita ler GB por erro de formato)
_MAX_NPNT = 5_000_000
_MAX_NDHK = 20_000_000
# Bytes após os 8 do magic ;;mbftri (loadtri.m: char, long, 3*char, long, long, char, long, long)
_HEADER_AFTER_MAGIC = 1 + 4 + 3 + 4 + 4 + 1 + 4 + 4


def canonical_ventricle_tri_path(case_dir: str) -> str:
    """Caminho canónico: case_dir/model/ventricle.tri (opcional no ECGsim 3.x)."""
    return os.path.abspath(
        os.path.join(os.path.expanduser(case_dir.strip()), "model", "ventricle.tri")
    )


def canonical_user_source_path(case_dir: str) -> str:
    """TMP ventricular exportado (matriz MBF user.source)."""
    return os.path.abspath(
        os.path.join(
            os.path.expanduser(case_dir.strip()),
            "ventricular_beats",
            "beat1",
            "user.source",
        )
    )


def case_dir_has_minimal_ecgsim3_export(case_dir: str) -> bool:
    """
    Export mínimo real ECGsim 3.0.1 / 3.x para readECGsim/export_ecgsim_aligned + main.py:
    model/, ecgs/, ≥1 *.refECG, ventricular_beats/beat1/user.source.
    """
    ap = _norm_abs(case_dir)
    model = os.path.join(ap, "model")
    ecgs = os.path.join(ap, "ecgs")
    src = canonical_user_source_path(ap)
    if not os.path.isdir(model) or not os.path.isdir(ecgs):
        return False
    if not os.path.isfile(src):
        return False
    try:
        names = os.listdir(ecgs)
    except OSError:
        return False
    return any(n.lower().endswith(".refecg") for n in names)


def explain_minimal_ecgsim3_missing(case_dir: str) -> str:
    """Mensagem para RuntimeError quando falta o export mínimo."""
    ap = _norm_abs(case_dir)
    model = os.path.join(ap, "model")
    ecgs = os.path.join(ap, "ecgs")
    src = canonical_user_source_path(ap)
    parts = [
        f"Pasta do caso: {ap!r}",
        f"  model/ existe: {os.path.isdir(model)}",
        f"  ecgs/ existe: {os.path.isdir(ecgs)}",
        f"  ventricular_beats/beat1/user.source existe: {os.path.isfile(src)}",
    ]
    if os.path.isdir(ecgs):
        try:
            ref = [n for n in os.listdir(ecgs) if n.lower().endswith(".refecg")]
            parts.append(f"  ficheiros .refECG em ecgs/: {len(ref)}")
        except OSError as exc:
            parts.append(f"  (erro ao listar ecgs/: {exc!r})")
    return (
        "Export ECGsim 3.x incompleto para o pipeline (critério mínimo).\n"
        "São necessários: pastas model/ e ecgs/, pelo menos um ficheiro ecgs/*.refECG, "
        "e ventricular_beats/beat1/user.source (TMP exportado).\n"
        + "\n".join(parts)
    )


def _norm_abs(p: str) -> str:
    return os.path.abspath(os.path.expanduser((p or "").strip()))


def _ventricle_tri_fallback_basenames() -> List[str]:
    """Nomes .tri alternativos (só em model/ ou ECGSIM_MODEL_DIR), sem ventricle.tri."""
    raw = os.environ.get("ECGSIM_VENTRICLE_TRI_FALLBACK", "heart.tri").strip()
    if not raw:
        raw = "heart.tri"
    return [p.strip() for p in raw.split(",") if p.strip()]


def _ventricle_tri_candidate_basenames() -> List[str]:
    """Ordem: ventricle.tri, depois fallbacks da env, sem duplicar (case-insensitive)."""
    seen: set[str] = set()
    out: List[str] = []
    for name in ["ventricle.tri"] + _ventricle_tri_fallback_basenames():
        key = name.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(name)
    return out


def resolve_valid_ventricle_tri_mesh(case_dir: str) -> Optional[Tuple[str, Dict[str, Any]]]:
    """
    Primeiro ficheiro que passe validate_mbf_tri_mesh na ordem:
    case_dir/model -> ECGSIM_MODEL_DIR -> Geometric Files do projeto; ou None.
    """
    for p, _label in _iter_tri_candidates_for_resolution(case_dir):
        if not os.path.isfile(p):
            continue
        try:
            summary = validate_mbf_tri_mesh(p)
        except ValueError:
            continue
        return p, summary
    return None


def _paths_from_ecgsim_model_dir() -> List[Tuple[str, str]]:
    """
    Candidatos a partir de ECGSIM_MODEL_DIR.

    Aceita:
    - diretório existente → candidatos ventricle.tri e fallbacks (ECGSIM_VENTRICLE_TRI_FALLBACK)
    - ficheiro existente com basename ventricle.tri
    """
    raw = os.environ.get("ECGSIM_MODEL_DIR", "").strip()
    if not raw:
        return []
    ap = _norm_abs(raw)
    out: List[Tuple[str, str]] = []
    if os.path.isfile(ap) and os.path.basename(ap).lower() == "ventricle.tri":
        out.append((ap, "ECGSIM_MODEL_DIR (ficheiro ventricle.tri)"))
        return out
    if os.path.isdir(ap):
        for fname in _ventricle_tri_candidate_basenames():
            tri = os.path.join(ap, fname)
            out.append((tri, f"ECGSIM_MODEL_DIR/{fname}"))
    return out


def _project_geometric_dirs(project_root: Optional[str] = None) -> List[str]:
    """
    Pastas opcionais de geometria no projeto para fallback de .tri.
    """
    from ecgsim_paths import repo_root_str

    root = _norm_abs(project_root or repo_root_str())
    return [
        os.path.join(root, "Geometric Files"),
        os.path.join(root, "GeometricFiles"),
    ]


def _iter_tri_candidates_for_resolution(case_dir: str) -> List[Tuple[str, str]]:
    """
    Ordem de resolução efetiva para malha .tri:
    1) export do caso (model/)
    2) ECGSIM_MODEL_DIR
    3) pastas de geometria do projeto (Geometric Files)
    """
    ap = _norm_abs(case_dir)
    ordered: List[Tuple[str, str]] = []

    def add(path: str, label: str) -> None:
        p = _norm_abs(path)
        if any(_norm_abs(x[0]) == p for x in ordered):
            return
        ordered.append((p, label))

    for fname in _ventricle_tri_candidate_basenames():
        add(os.path.join(ap, "model", fname), f"export do caso (model/{fname})")

    for p, lbl in _paths_from_ecgsim_model_dir():
        add(p, lbl)

    for gdir in _project_geometric_dirs():
        for fname in _ventricle_tri_candidate_basenames():
            add(os.path.join(gdir, fname), f"projeto/{os.path.basename(gdir)}/{fname}")
    return ordered


def iter_search_paths(project_root: str, case_dir: str) -> List[Tuple[str, str]]:
    """
    Lista ordenada de (caminho_absoluto, etiqueta) para diagnóstico e procura
    de cópias externas. Sem duplicar o mesmo caminho normalizado.
    """
    root = _norm_abs(project_root)
    case = _norm_abs(case_dir)
    ordered: List[Tuple[str, str]] = []

    def add(path: str, label: str) -> None:
        p = _norm_abs(path)
        if any(_norm_abs(x[0]) == p for x in ordered):
            return
        ordered.append((p, label))

    for p, lbl in _paths_from_ecgsim_model_dir():
        add(p, lbl)
    for fname in _ventricle_tri_candidate_basenames():
        add(os.path.join(case, "model", fname), f"export do caso (model/{fname})")
    for gdir in _project_geometric_dirs(root):
        for fname in _ventricle_tri_candidate_basenames():
            add(os.path.join(gdir, fname), f"projeto/{os.path.basename(gdir)}/{fname}")
    for fname in _ventricle_tri_candidate_basenames():
        add(os.path.join(root, "model", fname), f"projeto/model/{fname}")
        add(os.path.join(root, "ECGsim", "model", fname), f"projeto/ECGsim/model/{fname}")
        add(os.path.join(root, "ECGSim", "model", fname), f"projeto/ECGSim/model/{fname}")
    return ordered


def validate_mbf_tri_mesh(path: str) -> Dict[str, Any]:
    """
    Valida ventricle.tri no formato MBF ASCII ou binário (loadtri.m).

    ASCII: Npnt, matriz 4×Npnt floats (índice + xyz), opcional Ndhk e 4×Ndhk inteiros.
    Binário: magic ;;mbftri e cabeçalho compatível com fread em loadtri.m.

    Raises:
        ValueError: ficheiro inválido, vazio ou formato desconhecido.
    """
    ap = _norm_abs(path)
    if not os.path.isfile(ap):
        raise ValueError(f"não é ficheiro: {ap!r}")
    size = os.path.getsize(ap)
    if size == 0:
        raise ValueError("ficheiro vazio")

    with open(ap, "rb") as f:
        head = f.read(max(64, 8 + _HEADER_AFTER_MAGIC))

    if len(head) >= 8 and head[:8] == MBF_TRI_MAGIC:
        return _validate_binary_mbftri(ap, size)

    return _validate_ascii_mbftri(ap)


def _validate_binary_mbftri(path: str, size: int) -> Dict[str, Any]:
    with open(path, "rb") as f:
        magic = f.read(8)
        if magic != MBF_TRI_MAGIC:
            raise ValueError("cabeçalho binário inválido (magic ;;mbftri em falta)")
        # Alinha com loadtri.m: char, int32, 3*char, npnt, nc, char, ndhk, nv
        chunk = f.read(_HEADER_AFTER_MAGIC)
        if len(chunk) < _HEADER_AFTER_MAGIC:
            raise ValueError("ficheiro binário demasiado curto após o magic")
        off = 0
        off += 1  # char
        hs = struct.unpack_from("<i", chunk, off)[0]
        off += 4
        off += 3  # 3 chars
        npnt = struct.unpack_from("<i", chunk, off)[0]
        off += 4
        nc = struct.unpack_from("<i", chunk, off)[0]
        off += 4
        off += 1  # char
        ndhk = struct.unpack_from("<i", chunk, off)[0]
        off += 4
        nv = struct.unpack_from("<i", chunk, off)[0]
        off += 4

    if npnt <= 0 or npnt > _MAX_NPNT:
        raise ValueError(f"npnt binário fora do intervalo plausível: {npnt}")
    if nc <= 0 or nc > 16:
        raise ValueError(f"nc (componentes por vértice) inválido: {nc}")
    expected = 8 + _HEADER_AFTER_MAGIC + nc * npnt * 8
    if ndhk > 0:
        if ndhk > _MAX_NDHK or nv <= 0 or nv > 16:
            raise ValueError(f"ndhk/nv binário inválido: ndhk={ndhk}, nv={nv}")
        expected += nv * ndhk * 4
    if size < expected:
        raise ValueError(
            f"tamanho do ficheiro ({size} bytes) inferior ao esperado para a malha "
            f"(npnt={npnt}, nc={nc}, ndhk={ndhk}, nv={nv}; mínimo ~{expected})."
        )
    _ = hs  # reservado no formato MBF; não validamos significado
    return {
        "path": path,
        "mode": "binary",
        "npnt": int(npnt),
        "ndhk": int(ndhk) if ndhk > 0 else 0,
        "nc": int(nc),
        "nv": int(nv),
    }


def _token_stream_text(path: str) -> Iterator[str]:
    """Gera tokens alfanuméricos/sinal do ficheiro texto (whitespace-separated)."""
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            for tok in line.split():
                yield tok


def _validate_ascii_mbftri(path: str) -> Dict[str, Any]:
    peek = b""
    with open(path, "rb") as f:
        peek = f.read(8)
    if peek.startswith(MBF_TRI_MAGIC):
        raise ValueError("ficheiro parece binário (;;mbftri) mas caiu no ramo ASCII")

    gen = _token_stream_text(path)
    try:
        npnt = int(next(gen))
    except StopIteration as exc:
        raise ValueError("ficheiro ASCII vazio ou sem Npnt inicial") from exc
    if npnt <= 0 or npnt > _MAX_NPNT:
        raise ValueError(
            "cabeçalho ASCII inválido: Npnt deve ser inteiro positivo "
            f"razoável (obtido {npnt})"
        )

    need_floats = 4 * npnt
    for i in range(need_floats):
        try:
            float(next(gen))
        except StopIteration as exc:
            raise ValueError(
                f"ASCII: faltam floats de vértices (lidos {i}, esperados {need_floats})"
            ) from exc

    ndhk_val = 0
    try:
        t = next(gen)
    except StopIteration:
        t = None
    if t is not None:
        try:
            ndhk = int(t)
        except ValueError as exc:
            raise ValueError(f"ASCII: após vértices esperava-se Ndhk inteiro, obtido {t!r}") from exc
        if ndhk < 0 or ndhk > _MAX_NDHK:
            raise ValueError(f"ndhk ASCII fora do intervalo: {ndhk}")
        if ndhk > 0:
            need_i = 4 * ndhk
            for j in range(need_i):
                try:
                    int(next(gen))
                except StopIteration as exc:
                    raise ValueError(
                        f"ASCII: faltam índices de triângulos (lidos {j}, esperados {need_i})"
                    ) from exc
            ndhk_val = ndhk

    return {
        "path": path,
        "mode": "ascii",
        "npnt": int(npnt),
        "ndhk": int(ndhk_val),
    }


def find_first_valid_ventricle_tri_outside_canonical(
    project_root: str, case_dir: str, canonical_path: str
) -> Optional[Tuple[str, str, Dict[str, Any]]]:
    """
    Primeiro ficheiro existente != canónico que passa validate_mbf_tri_mesh.
    Devolve (path, label, summary) ou None.
    """
    canon = _norm_abs(canonical_path)
    for p, label in iter_search_paths(project_root, case_dir):
        if _norm_abs(p) == canon:
            continue
        if not os.path.isfile(p):
            continue
        try:
            summary = validate_mbf_tri_mesh(p)
        except ValueError:
            continue
        return p, label, summary
    return None


def format_searched_paths_lines(project_root: str, case_dir: str) -> str:
    lines = []
    for p, label in iter_search_paths(project_root, case_dir):
        exists = os.path.isfile(p)
        lines.append(f"  - [{label}] {p}  ({'existe' if exists else 'não existe'})")
    return "\n".join(lines)


def explain_missing_ventricle_tri(
    case_dir: str,
    project_root: str,
    *,
    model_sample: Optional[List[str]] = None,
    found_elsewhere: Optional[str] = None,
) -> str:
    """Texto longo para RuntimeError / UI."""
    ap = _norm_abs(case_dir)
    expected = canonical_ventricle_tri_path(case_dir)
    sample_txt = ""
    if model_sample is not None:
        sample_txt = f"\nConteúdo atual de model\\ (amostra): {model_sample}\n"
    search_block = format_searched_paths_lines(project_root, case_dir)
    base = (
        f"O ficheiro ventricle.tri (malha ventricular do ECGsim) deve ser fornecido pelo export completo.\n"
        f"Caminho preferido para MATLAB/readECGsim:\n  {expected}\n"
        f"Pasta do caso: {ap!r}\n"
        f"{sample_txt}"
        "Exporte o caso completo no ECGsim (inclui geometria em model\\).\n"
        "Se só existir outro .tri MBF em model\\ (ex.: heart.tri), readECGsim.m usa-o quando "
        "ventricle.tri falta (variável de ambiente ECGSIM_VENTRICLE_TRI_FALLBACK; omissão heart.tri).\n"
        "Opcionalmente defina ECGSIM_MODEL_DIR para uma pasta ou ficheiro que contenha uma cópia "
        "válida — o Python indicará se encontrar; o MATLAB lê malhas em model\\ do export.\n"
        f"Caminhos considerados na procura:\n{search_block}\n"
    )
    if found_elsewhere:
        base += (
            f"\nFoi encontrada uma malha válida em:\n  {found_elsewhere}\n"
            f"Copie esse ficheiro para:\n  {expected}\n"
            "(ou refaça o export completo no ECGsim para esta pasta do caso.)\n"
        )
    return base


def log_ventricle_tri_error(message: str) -> None:
    print(f"[ECGsim] ventricle.tri: {message}", file=sys.stderr)


def validate_case_for_pipeline_or_raise(case_dir: str, project_root: Optional[str] = None) -> None:
    """
    Valida export mínimo ECGsim 3.x; se ventricle.tri existir, exige MBF válido.
    Sem ventricle.tri não falha (readECGsim.m patcheado + dados reais user.source / .refECG).
    """
    from ecgsim_paths import repo_root_str

    root = _norm_abs(project_root or repo_root_str())
    ap = _norm_abs(case_dir)
    if not case_dir_has_minimal_ecgsim3_export(ap):
        raise RuntimeError(explain_minimal_ecgsim3_missing(ap))

    expected = canonical_ventricle_tri_path(ap)
    if os.path.isfile(expected):
        try:
            summary = validate_mbf_tri_mesh(expected)
        except ValueError as exc:
            log_ventricle_tri_error(f"malha inválida ou corrompida em {expected!r}: {exc}")
            raise RuntimeError(
                f"ventricle.tri existe mas não é um ficheiro MBF .tri válido (loadtri/ECGsim):\n"
                f"  {expected!r}\n"
                f"Detalhe: {exc}\n"
                "Substitua por uma cópia do export do ECGsim ou remova o ficheiro corrupto."
            ) from exc
        print(
            f"[ECGsim] ventricle.tri (export do caso): {expected!r}  "
            f"modo={summary.get('mode')}, npnt={summary.get('npnt')}, ndhk={summary.get('ndhk', 0)}"
        )
        return

    alt = resolve_valid_ventricle_tri_mesh(ap)
    if alt:
        alt_path, summary = alt
        print(
            f"[ECGsim] model/ventricle.tri ausente — malha MBF válida em {alt_path!r} "
            f"(fallback ECGSIM_VENTRICLE_TRI_FALLBACK; readECGsim.m usa o mesmo critério). "
            f"modo={summary.get('mode')}, npnt={summary.get('npnt')}, ndhk={summary.get('ndhk', 0)}"
        )
        return

    print(
        "[ECGsim] Aviso: model/ventricle.tri ausente — malha 3D ventricular e endoVER por vértice "
        "não vêm da geometria; o pipeline usa TMP (user.source) e ECG (.refECG) exportados pelo ECGsim."
    )
    elsewhere = find_first_valid_ventricle_tri_outside_canonical(root, ap, expected)
    if elsewhere:
        alt_path, alt_label, _ = elsewhere
        print(
            f"[ECGsim] Aviso: existe ventricle.tri MBF válido em {alt_path!r} ({alt_label}). "
            f"Opcional: copiar para {expected} para activar endoVER/malha no MATLAB."
        )


def validate_case_ventricle_tri_or_raise(case_dir: str, project_root: Optional[str] = None) -> None:
    """Alias histórico — igual a validate_case_for_pipeline_or_raise."""
    validate_case_for_pipeline_or_raise(case_dir, project_root)


def case_dir_has_valid_canonical_ventricle_tri(case_dir: str) -> bool:
    """
    True se existir em case_dir/model/ uma malha .tri MBF válida: ventricle.tri ou um nome em
    ECGSIM_VENTRICLE_TRI_FALLBACK (omissão heart.tri). Mantém o nome da função por compatibilidade
    com o dashboard e ecgsim_workflow.
    """
    return resolve_valid_ventricle_tri_mesh(case_dir) is not None


# --- Opcional: malha alternativa só para visualização (não substitui .tri) ---


def describe_optional_mesh_only_for_viz(project_root: Optional[str] = None) -> Dict[str, Any]:
    """
    Valida presença mínima de vértices/faces em .obj ou .ply (ASCII).
    Não equivale ao modelo ECGsim; apenas para visualização experimental.
    Usa ECGSIM_VENTRICLE_MESH_ALT (absoluto ou relativo à raiz do projeto se project_root for dado).
    """
    raw = os.environ.get("ECGSIM_VENTRICLE_MESH_ALT", "").strip()
    if not raw:
        return {"configured": False, "path": "", "message": ""}
    if not os.path.isabs(raw) and project_root:
        raw = os.path.join(os.path.abspath(project_root), raw)
    ap = _norm_abs(raw)
    if not os.path.isfile(ap):
        return {
            "configured": True,
            "path": ap,
            "valid": False,
            "message": f"ficheiro inexistente: {ap!r}",
        }
    ext = os.path.splitext(ap)[1].lower()
    if ext == ".obj":
        info = _scan_wavefront_obj_minimal(ap)
    elif ext == ".ply":
        info = _scan_ply_ascii_minimal(ap)
    else:
        return {
            "configured": True,
            "path": ap,
            "valid": False,
            "message": "formato não suportado (use .obj ou .ply ASCII)",
        }
    info["configured"] = True
    info["path"] = ap
    info["message"] = (
        "Malha alternativa apenas para visualização experimental — "
        "não substitui ventricle.tri do ECGsim nem o pipeline MATLAB."
    )
    return info


def _scan_wavefront_obj_minimal(path: str) -> Dict[str, Any]:
    n_v = 0
    n_f = 0
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if line.startswith("v "):
                n_v += 1
            elif line.startswith("f "):
                n_f += 1
    ok = n_v >= 3 and n_f >= 1
    return {"valid": ok, "n_vertices": n_v, "n_faces": n_f}


def _scan_ply_ascii_minimal(path: str) -> Dict[str, Any]:
    with open(path, encoding="utf-8", errors="replace") as f:
        line = f.readline()
        if "ply" not in line.lower():
            return {"valid": False, "n_vertices": 0, "n_faces": 0}
        fmt = ""
        n_verts = 0
        for _ in range(200):
            line = f.readline()
            if not line:
                break
            ls = line.strip().lower()
            if ls.startswith("format "):
                fmt = ls
            if ls.startswith("element vertex "):
                n_verts = int(ls.split()[-1])
            if ls == "end_header":
                break
        if "ascii" not in fmt:
            return {"valid": False, "n_vertices": 0, "n_faces": 0}
    return {"valid": n_verts >= 3, "n_vertices": n_verts, "n_faces": 0}
