"""
Validação e classificação de importações ECGsim: pasta de export, ZIP e ficheiros soltos.

Usado pelo dashboard didático e por ``case_manager`` para não duplicar lógica.
"""

from __future__ import annotations

import os
import tempfile
import zipfile
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import srcpreprocess as pre
import srcventricle_tri as vtri


# Extensões reconhecidas para importação parcial
_EXT_MAT = ".mat"
_EXT_REFECG = ".refecg"
_EXT_TRI = ".tri"
_EXT_CSV = ".csv"


@dataclass
class ImportInspection:
    """Resultado de inspeção de uma origem (pasta, ZIP ou ficheiro)."""

    kind: str  # full_export | partial_folder | zip | single_file | invalid
    ok: bool
    message: str
    canonical_case_dir: str = ""
    # Ficheiros soltos detectados (caminhos absolutos após extração/cópia)
    loose_files: Dict[str, str] = field(default_factory=dict)
    # Metadados adicionais
    details: Dict[str, Any] = field(default_factory=dict)


def _norm(p: str) -> str:
    return os.path.abspath(os.path.expanduser((p or "").strip()))


def export_flags(case_dir: str, *, project_root: str = "") -> Dict[str, bool]:
    """Sinalizadores úteis para UI e catálogo."""
    ap = _norm(case_dir)
    mat_ok = False
    root = (project_root or "").strip()
    if root:
        mat_ok = os.path.isfile(os.path.join(_norm(root), "analysis_export", "ecgsim_aligned.mat"))
    return {
        "has_model": os.path.isdir(os.path.join(ap, "model")),
        "has_ecgs": os.path.isdir(os.path.join(ap, "ecgs")),
        "minimal_export": vtri.case_dir_has_minimal_ecgsim3_export(ap),
        "has_ventricle_tri": vtri.case_dir_has_valid_canonical_ventricle_tri(ap),
        "has_aligned_mat": mat_ok,
    }


def validate_export_folder(raw_path: str, *, project_root: str = "") -> ImportInspection:
    """
    Valida pasta de export ECGsim (ou invólucro com um único caso), como ``resolve_ecgsim_case_dir_or_raise``.
    """
    if not (raw_path or "").strip():
        return ImportInspection("invalid", False, "Caminho vazio.")
    try:
        canon = pre.resolve_ecgsim_case_dir_or_raise(raw_path)
    except RuntimeError as exc:
        return ImportInspection("invalid", False, str(exc))
    flags = export_flags(canon, project_root=project_root)
    msg_parts = [
        "Export reconhecido.",
        f"model/: {flags['has_model']}",
        f"ecgs/: {flags['has_ecgs']}",
        f"export mínimo ECGsim 3.x: {flags['minimal_export']}",
        f"ventricle.tri válido: {flags['has_ventricle_tri']}",
    ]
    kind = "full_export" if flags["minimal_export"] else "partial_folder"
    return ImportInspection(
        kind=kind,
        ok=True,
        message="; ".join(msg_parts),
        canonical_case_dir=canon,
        details={"flags": flags},
    )


def classify_single_file(path: str) -> Tuple[str, str]:
    """Devolve (categoria, descrição) para um ficheiro isolado."""
    ap = _norm(path)
    if not os.path.isfile(ap):
        return "unknown", "Não é um ficheiro existente."
    low = ap.lower()
    if low.endswith(_EXT_MAT):
        return "mat", "Ficheiro MATLAB (.mat) — útil se já existir ecgsim_aligned.mat ou export MATLAB."
    if low.endswith(_EXT_REFECG):
        return "refecg", "Referência ECGsim (.refECG) — requer pasta de caso com model/ecgs para pipeline completo."
    if low.endswith(_EXT_TRI):
        return "tri", "Malha MBF (.tri) — geometria ventricular; combine com export mínimo."
    if low.endswith(_EXT_CSV):
        return "csv", "CSV genérico — espera colunas tempo/sinal para visualização no dashboard."
    return "unknown", "Extensão não catalogada para importação guiada."


def _find_unique_export_root_in_zip(zf: zipfile.ZipFile) -> Optional[str]:
    """
    Procura um único diretório de topo que contenha model/ e ecgs/ (caminhos ZIP usam '/').
    """
    all_names = zf.namelist()
    candidates: set[str] = set()
    for name in all_names:
        name = name.replace("\\", "/")
        if "/model/" in name or name.endswith("/model/"):
            root = name.split("/model/")[0].rstrip("/")
            if root:
                candidates.add(root)
        if name.endswith("model/"):
            root = name[: -len("model/")].rstrip("/")
            if root:
                candidates.add(root)
    # Também: primeiro segmento se ecgs está em CaseName/ecgs/...
    for name in all_names:
        name = name.replace("\\", "/")
        parts = [p for p in name.split("/") if p]
        if len(parts) >= 2 and parts[1].lower() == "ecgs":
            candidates.add(parts[0])

    valid: List[str] = []
    for root in sorted(candidates):
        prefix = root + "/" if root else ""
        has_model = any(n.replace("\\", "/").startswith(prefix + "model/") for n in all_names)
        has_ecgs = any(n.replace("\\", "/").startswith(prefix + "ecgs/") for n in all_names)
        if has_model and has_ecgs:
            valid.append(root)

    if len(valid) == 1:
        return valid[0]
    if len(valid) == 0:
        return None
    # Múltiplos — não ambíguo de forma automática
    return "__ambiguous__"


def inspect_zip(zip_path: str) -> ImportInspection:
    """Lê estrutura do ZIP sem extrair (além de validar que abre)."""
    ap = _norm(zip_path)
    if not os.path.isfile(ap):
        return ImportInspection("invalid", False, f"ZIP inexistente: {ap!r}")
    if not zipfile.is_zipfile(ap):
        return ImportInspection("invalid", False, "O ficheiro não é um ZIP válido.")
    try:
        with zipfile.ZipFile(ap, "r") as zf:
            zf.testzip()
            names = zf.namelist()
            root = _find_unique_export_root_in_zip(zf)
    except zipfile.BadZipFile as exc:
        return ImportInspection("invalid", False, f"ZIP corrompido: {exc}")

    details: Dict[str, Any] = {"member_count": len(names)}
    if root == "__ambiguous__":
        return ImportInspection(
            "zip",
            False,
            "ZIP contém mais do que um candidato a export ECGsim (model+ecgs). "
            "Extraia manualmente ou reorganize o ZIP com um único caso na raiz.",
            details=details,
        )
    if root is None:
        return ImportInspection(
            "zip",
            False,
            "ZIP sem estrutura model/ + ecgs/ reconhecível. Confirme que exportou o caso completo do ECGsim.",
            details=details,
        )
    details["zip_internal_root"] = root
    return ImportInspection(
        "zip",
        True,
        f"ZIP válido; raiz interna do caso: {root!r}",
        details=details,
    )


def extract_zip_to_directory(
    zip_path: str,
    dest_dir: str,
    *,
    strip_root: Optional[str] = None,
) -> str:
    """
    Extrai ZIP para ``dest_dir``. Se ``strip_root`` for indicado (ex.: 'MeuCaso'),
    apenas entradas sob esse prefixo são extraídas e o conteúdo fica diretamente em dest_dir.
    Devolve o caminho absoluto esperado da pasta do caso (com model/ e ecgs/).
    """
    os.makedirs(dest_dir, exist_ok=True)
    ap = _norm(zip_path)
    strip = (strip_root or "").replace("\\", "/").strip().strip("/")

    with zipfile.ZipFile(ap, "r") as zf:
        for member in zf.infolist():
            name = member.filename.replace("\\", "/")
            if member.is_dir():
                continue
            if strip:
                prefix = strip + "/"
                if not name.startswith(prefix):
                    continue
                rel = name[len(prefix) :]
            else:
                rel = name
            rel = rel.lstrip("/")
            if not rel or rel.endswith("/"):
                continue
            out_path = os.path.join(dest_dir, rel.replace("/", os.sep))
            os.makedirs(os.path.dirname(out_path), exist_ok=True)
            with zf.open(member, "r") as src, open(out_path, "wb") as dst:
                dst.write(src.read())

    # Pasta do caso = dest_dir se já tem model ecgs, senão procurar um nível
    if os.path.isdir(os.path.join(dest_dir, "model")) and os.path.isdir(os.path.join(dest_dir, "ecgs")):
        return _norm(dest_dir)
    # Um subdiretório único?
    try:
        subs = [d for d in os.listdir(dest_dir) if os.path.isdir(os.path.join(dest_dir, d))]
    except OSError:
        subs = []
    if len(subs) == 1:
        child = os.path.join(dest_dir, subs[0])
        if os.path.isdir(os.path.join(child, "model")) and os.path.isdir(os.path.join(child, "ecgs")):
            return _norm(child)
    return _norm(dest_dir)


def import_zip_to_temp(zip_path: str) -> Tuple[str, ImportInspection]:
    """Extrai ZIP para diretório temporário e valida export. O chamador deve apagar ou mover."""
    insp = inspect_zip(zip_path)
    if not insp.ok:
        return "", insp
    root = insp.details.get("zip_internal_root") or ""
    tmp = tempfile.mkdtemp(prefix="ecgsim_zip_")
    try:
        case_path = extract_zip_to_directory(zip_path, tmp, strip_root=str(root) if root else None)
        val = validate_export_folder(case_path)
        if not val.ok:
            return tmp, ImportInspection(
                "zip",
                False,
                "ZIP extraído mas export incompleto: " + val.message,
                details={"temp_dir": tmp, **val.details},
            )
        val.details["temp_dir"] = tmp
        val.details["zip_internal_root"] = root
        return val.canonical_case_dir or case_path, val
    except Exception as exc:
        return tmp, ImportInspection("zip", False, f"Erro na extração: {exc}", details={"temp_dir": tmp})


def validate_loose_files(paths: List[str]) -> ImportInspection:
    """Resume um conjunto de ficheiros soltos (após upload)."""
    cats: Dict[str, List[str]] = {}
    for p in paths:
        ap = _norm(p)
        if not os.path.isfile(ap):
            continue
        cat, _ = classify_single_file(ap)
        cats.setdefault(cat, []).append(ap)

    if not cats:
        return ImportInspection("invalid", False, "Nenhum ficheiro válido.")

    parts = [f"{k}: {len(v)} ficheiro(s)" for k, v in sorted(cats.items())]
    # Só CSV: pode usar dashboard em data_processed
    if set(cats.keys()) <= {"csv"}:
        return ImportInspection(
            "single_file",
            True,
            "Apenas CSV — pode indicar a pasta em «Pasta com CSV» ou copiar para data_processed. "
            + "; ".join(parts),
            loose_files={os.path.basename(p): p for ps in cats.values() for p in ps},
            details={"categories": cats},
        )

    msg = (
        "Ficheiros parciais guardados. Para pipeline completo (MATLAB + main.py) é necessário "
        "export mínimo ECGsim 3.x (model/, ecgs/, user.source, .refECG). "
        + "; ".join(parts)
    )
    loose: Dict[str, str] = {}
    for ps in cats.values():
        for p in ps:
            loose[os.path.basename(p)] = p
    return ImportInspection(
        "single_file",
        True,
        msg,
        loose_files=loose,
        details={"categories": cats, "partial": True},
    )
