"""
Catálogo local de casos ECGsim: importação, cópia para ``cases/``, índice JSON e histórico de análises.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
import zipfile
from datetime import datetime, timezone
from secrets import token_hex
from typing import Any, Dict, List, Optional

from ecgsim_paths import repo_root_str

import ecgsim_import as eimp


INDEX_REL = os.path.join("analysis_export", "cases_index.json")
CASES_DIR_REL = "cases"


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _safe_slug(name: str) -> str:
    s = re.sub(r"[^\w\-.]+", "_", (name or "").strip(), flags=re.UNICODE)
    s = s.strip("._") or "caso"
    return s[:80]


def _new_case_id() -> str:
    return f"case_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{token_hex(3)}"


def _index_path(project_root: str) -> str:
    return os.path.join(project_root, INDEX_REL)


def _cases_root(project_root: str) -> str:
    return os.path.join(project_root, CASES_DIR_REL)


def load_index(project_root: Optional[str] = None) -> Dict[str, Any]:
    root = project_root or repo_root_str()
    path = _index_path(root)
    if not os.path.isfile(path):
        return {"version": 1, "cases": []}
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError):
        return {"version": 1, "cases": []}
    if not isinstance(data, dict):
        return {"version": 1, "cases": []}
    data.setdefault("version", 1)
    data.setdefault("cases", [])
    if not isinstance(data["cases"], list):
        data["cases"] = []
    return data


def save_index(project_root: str, data: Dict[str, Any]) -> None:
    path = _index_path(project_root)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
    os.replace(tmp, path)


def list_cases(project_root: Optional[str] = None) -> List[Dict[str, Any]]:
    return list(load_index(project_root).get("cases", []))


def get_case_by_id(case_id: str, project_root: Optional[str] = None) -> Optional[Dict[str, Any]]:
    for c in list_cases(project_root):
        if c.get("id") == case_id:
            return c
    return None


def set_active_case_dir(project_root: str, case_dir: str) -> str:
    """Grava ``ecgsim_case_dir.txt`` na raiz do projeto e define ``ECGSIM_CASE_DIR`` no processo."""
    case_dir = os.path.abspath(os.path.expanduser(case_dir.strip()))
    txt = os.path.join(project_root, "ecgsim_case_dir.txt")
    with open(txt, "w", encoding="utf-8") as fh:
        fh.write(case_dir + "\n")
    os.environ["ECGSIM_CASE_DIR"] = case_dir
    return txt


def append_analysis_history(
    case_id: str,
    entry: Dict[str, Any],
    project_root: Optional[str] = None,
) -> None:
    root = project_root or repo_root_str()
    data = load_index(root)
    entry = dict(entry)
    entry.setdefault("ts_utc", _utc_now_iso())
    for c in data["cases"]:
        if c.get("id") == case_id:
            hist = c.setdefault("analysis_history", [])
            if not isinstance(hist, list):
                hist = []
                c["analysis_history"] = hist
            hist.append(entry)
            break
    save_index(root, data)


def register_external_case(
    project_root: str,
    case_dir: str,
    display_name: str = "",
    *,
    sync_flags: bool = True,
) -> Dict[str, Any]:
    """Regista um caso já no disco sem copiar ficheiros."""
    val = eimp.validate_export_folder(case_dir, project_root=project_root)
    canon = val.canonical_case_dir if val.ok else os.path.abspath(os.path.expanduser(case_dir.strip()))
    flags = eimp.export_flags(canon, project_root=project_root) if sync_flags else {}
    rec = {
        "id": _new_case_id(),
        "display_name": display_name or os.path.basename(canon),
        "created_utc": _utc_now_iso(),
        "storage": "external",
        "case_dir": canon,
        "relative_to_project": None,
        "import_kind": val.kind,
        "validation_ok": val.ok,
        "validation_message": val.message,
        "flags": flags,
        "analysis_history": [],
    }
    data = load_index(project_root)
    data["cases"].insert(0, rec)
    save_index(project_root, data)
    return rec


def copy_case_into_project(
    project_root: str,
    source_case_dir: str,
    display_name: str = "",
) -> Dict[str, Any]:
    """Copia árvore do export para ``cases/<id>/export`` e regista no índice."""
    val = eimp.validate_export_folder(source_case_dir, project_root=project_root)
    if not val.ok:
        raise RuntimeError(val.message)
    canon = val.canonical_case_dir
    cid = _new_case_id()
    dest = os.path.join(_cases_root(project_root), cid, "export")
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    shutil.copytree(canon, dest, dirs_exist_ok=False)
    rel = os.path.relpath(dest, project_root)
    flags = eimp.export_flags(dest, project_root=project_root)
    rec = {
        "id": cid,
        "display_name": display_name or os.path.basename(canon),
        "created_utc": _utc_now_iso(),
        "storage": "copy",
        "case_dir": os.path.abspath(dest),
        "relative_to_project": rel.replace("\\", "/"),
        "import_kind": val.kind,
        "validation_ok": True,
        "validation_message": val.message,
        "flags": flags,
        "analysis_history": [],
    }
    data = load_index(project_root)
    data["cases"].insert(0, rec)
    save_index(project_root, data)
    return rec


def import_zip_file(
    project_root: str,
    zip_path: str,
    display_name: str = "",
) -> Dict[str, Any]:
    """Extrai ZIP para ``cases/<id>/export`` e valida."""
    insp = eimp.inspect_zip(zip_path)
    if not insp.ok:
        raise RuntimeError(insp.message)
    root_zip = str(insp.details.get("zip_internal_root") or "")
    cid = _new_case_id()
    dest = os.path.join(_cases_root(project_root), cid, "export")
    os.makedirs(dest, exist_ok=True)
    eimp.extract_zip_to_directory(zip_path, dest, strip_root=root_zip if root_zip else None)
    val = eimp.validate_export_folder(dest, project_root=project_root)
    if not val.ok:
        shutil.rmtree(os.path.join(_cases_root(project_root), cid), ignore_errors=True)
        raise RuntimeError("ZIP extraído mas export inválido: " + val.message)
    final_dir = val.canonical_case_dir or dest
    # Se resolve apontou para subpasta, usar esse caminho
    flags = eimp.export_flags(final_dir, project_root=project_root)
    rel = os.path.relpath(final_dir, project_root)
    rec = {
        "id": cid,
        "display_name": display_name or _safe_slug(os.path.basename(zip_path).replace(".zip", "")),
        "created_utc": _utc_now_iso(),
        "storage": "zip",
        "case_dir": final_dir,
        "relative_to_project": rel.replace("\\", "/"),
        "import_kind": "full_export",
        "validation_ok": True,
        "validation_message": val.message,
        "flags": flags,
        "analysis_history": [],
        "source_zip": os.path.basename(zip_path),
    }
    data = load_index(project_root)
    data["cases"].insert(0, rec)
    save_index(project_root, data)
    return rec


def import_zip_bytes(
    project_root: str,
    data_bytes: bytes,
    filename: str = "upload.zip",
    display_name: str = "",
) -> Dict[str, Any]:
    """Guarda bytes num ZIP temporário e delega em ``import_zip_file``."""
    tmp = tempfile.NamedTemporaryFile(suffix=".zip", delete=False)
    try:
        tmp.write(data_bytes)
        tmp.flush()
        tmp.close()
        return import_zip_file(
            project_root,
            tmp.name,
            display_name or _safe_slug(filename.replace(".zip", "")),
        )
    finally:
        try:
            os.unlink(tmp.name)
        except OSError:
            pass


def save_loose_uploads(
    project_root: str,
    files: Dict[str, bytes],
    display_name: str = "upload_parcial",
) -> Dict[str, Any]:
    """
    Grava ficheiros soltos em ``cases/<id>/partial/`` e regista como importação parcial.
    ``files``: nome lógico -> conteúdo binário.
    """
    cid = _new_case_id()
    partial = os.path.join(_cases_root(project_root), cid, "partial")
    os.makedirs(partial, exist_ok=True)
    saved: Dict[str, str] = {}
    for name, content in files.items():
        safe = os.path.basename(name).replace("..", "_")
        if not safe:
            continue
        path = os.path.join(partial, safe)
        with open(path, "wb") as fh:
            fh.write(content)
        saved[safe] = path
    paths = list(saved.values())
    insp = eimp.validate_loose_files(paths)
    rec = {
        "id": cid,
        "display_name": display_name,
        "created_utc": _utc_now_iso(),
        "storage": "partial",
        "case_dir": partial,
        "relative_to_project": os.path.relpath(partial, project_root).replace("\\", "/"),
        "import_kind": insp.kind,
        "validation_ok": insp.ok,
        "validation_message": insp.message,
        "flags": {},
        "loose_files": saved,
        "analysis_history": [],
    }
    data = load_index(project_root)
    data["cases"].insert(0, rec)
    save_index(project_root, data)
    return rec


def refresh_case_flags(case_id: str, project_root: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Atualiza ``flags`` no índice para um caso existente."""
    root = project_root or repo_root_str()
    data = load_index(root)
    for c in data["cases"]:
        if c.get("id") == case_id:
            d = c.get("case_dir") or ""
            if os.path.isdir(d):
                c["flags"] = eimp.export_flags(d, project_root=root)
            save_index(root, data)
            return c
    return None
