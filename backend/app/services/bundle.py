from __future__ import annotations

import hashlib
import io
import json
import zipfile
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.custom_equation import SavedCustomEquation
from app.models.project import Project
from app.models.saved_analysis import SavedAnalysis
from app.models.table import DataTable

# Fixed timestamp for deterministic zip output.
_FIXED_ZIP_TIME = (1980, 1, 1, 0, 0, 0)


def _dump(value: Any) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_project_bundle(db: Session, owner_id: int, project_id: int) -> bytes:
    project = db.scalar(
        select(Project).where(Project.id == project_id, Project.owner_id == owner_id)
    )
    if project is None:
        raise ValueError("Project not found")

    tables = list(
        db.scalars(
            select(DataTable).where(DataTable.project_id == project_id).order_by(DataTable.id)
        ).all()
    )
    equations = list(
        db.scalars(
            select(SavedCustomEquation)
            .where(SavedCustomEquation.project_id == project_id)
            .order_by(SavedCustomEquation.id)
        ).all()
    )

    entries: dict[str, bytes] = {}

    project_payload = {
        "id": project.id,
        "name": project.name,
        "description": project.description,
        "created_at": project.created_at.isoformat() if project.created_at else None,
        "updated_at": project.updated_at.isoformat() if project.updated_at else None,
    }
    entries["project.json"] = _dump(project_payload)

    table_index: list[dict[str, Any]] = []
    for table in tables:
        analyses = list(
            db.scalars(
                select(SavedAnalysis)
                .where(SavedAnalysis.table_id == table.id)
                .order_by(SavedAnalysis.id)
            ).all()
        )
        table_payload = {
            "id": table.id,
            "name": table.name,
            "kind": table.kind,
            "columns": table.columns,
            "rows": table.rows,
            "graph_export_defaults": table.graph_export_defaults,
            "graph_settings": table.graph_settings,
            "volcano_graph_settings": table.volcano_graph_settings,
            "roc_graph_settings": table.roc_graph_settings,
            "bland_altman_graph_settings": table.bland_altman_graph_settings,
            "created_at": table.created_at.isoformat() if table.created_at else None,
            "updated_at": table.updated_at.isoformat() if table.updated_at else None,
        }
        table_path = f"tables/{table.id}.json"
        entries[table_path] = _dump(table_payload)
        table_index.append({"id": table.id, "name": table.name, "path": table_path})

        if analyses:
            analysis_payload = [
                {
                    "id": a.id,
                    "analysis_key": a.analysis_key,
                    "title": a.title,
                    "params": a.params,
                    "result": a.result,
                    "summary": a.summary,
                    "table_fingerprint": a.table_fingerprint,
                    "pinned": a.pinned,
                    "version": a.version,
                    "created_at": a.created_at.isoformat() if a.created_at else None,
                    "updated_at": a.updated_at.isoformat() if a.updated_at else None,
                }
                for a in analyses
            ]
            entries[f"analyses/{table.id}.json"] = _dump(analysis_payload)

    entries["tables/index.json"] = _dump(table_index)

    if equations:
        eq_payload = [
            {
                "id": e.id,
                "name": e.name,
                "expression": e.expression,
                "parameters": e.parameters,
            }
            for e in equations
        ]
        entries["custom_equations.json"] = _dump(eq_payload)

    # Manifest with hashes.
    manifest_files = []
    for name in sorted(entries):
        manifest_files.append(
            {"path": name, "sha256": _sha256(entries[name]), "size": len(entries[name])}
        )
    manifest = {
        "format": "refract-bundle",
        "version": 1,
        "project_id": project.id,
        "project_name": project.name,
        "created_at": project.updated_at.isoformat() if project.updated_at else None,
        "files": manifest_files,
    }
    entries["manifest.json"] = _dump(manifest)

    # Build zip deterministically.
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for name in sorted(entries):
            info = zipfile.ZipInfo(filename=name, date_time=_FIXED_ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, entries[name])
    return buffer.getvalue()


def validate_project_bundle(data: bytes) -> dict[str, object]:
    """Validate a bundle without writing to the database."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except (zipfile.BadZipFile, OSError) as exc:
        raise ValueError("Bundle is not a valid zip file") from exc

    names = set(archive.namelist())
    if "manifest.json" not in names or "project.json" not in names:
        raise ValueError("Bundle is missing required files")

    try:
        manifest = json.loads(archive.read("manifest.json"))
        project_payload = json.loads(archive.read("project.json"))
    except (json.JSONDecodeError, KeyError, OSError) as exc:
        raise ValueError("Bundle contains invalid JSON") from exc

    if not isinstance(manifest, dict) or manifest.get("format") != "refract-bundle":
        raise ValueError("Bundle manifest is invalid")

    for entry in manifest.get("files", []):
        path = entry.get("path")
        if not isinstance(path, str) or path not in names:
            raise ValueError(f"Bundle is missing file {path}")
        content = archive.read(path)
        if _sha256(content) != entry.get("sha256"):
            raise ValueError(f"Bundle checksum mismatch for {path}")
        if len(content) != entry.get("size"):
            raise ValueError(f"Bundle size mismatch for {path}")

    project_name = project_payload.get("name")
    if not isinstance(project_name, str) or not project_name.strip():
        raise ValueError("Bundle project name is invalid")

    table_index = []
    if "tables/index.json" in names:
        table_index = json.loads(archive.read("tables/index.json"))
    if not isinstance(table_index, list):
        raise ValueError("Bundle table index is invalid")

    analysis_count = 0
    for item in table_index:
        if not isinstance(item, dict):
            raise ValueError("Bundle table index entry is invalid")
        path = item.get("path")
        if not isinstance(path, str) or path not in names:
            raise ValueError("Bundle table entry is invalid")
        payload = json.loads(archive.read(path))
        if not isinstance(payload, dict):
            raise ValueError("Bundle table payload is invalid")
        analysis_path = f"analyses/{item.get('id')}.json"
        if analysis_path in names:
            analyses = json.loads(archive.read(analysis_path))
            if not isinstance(analyses, list):
                raise ValueError("Bundle analysis payload is invalid")
            analysis_count += len(analyses)

    equation_count = 0
    if "custom_equations.json" in names:
        equations = json.loads(archive.read("custom_equations.json"))
        if not isinstance(equations, list):
            raise ValueError("Bundle custom equations payload is invalid")
        equation_count = len(equations)

    return {
        "valid": True,
        "project_name": project_name,
        "table_count": len(table_index),
        "equation_count": equation_count,
        "analysis_count": analysis_count,
    }


def restore_project_bundle(db: Session, owner_id: int, data: bytes) -> Project:
    """Restore a project from an exported bundle and verify its contents."""
    validate_project_bundle(data)

    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except (zipfile.BadZipFile, OSError) as exc:
        raise ValueError("Bundle is not a valid zip file") from exc

    names = set(archive.namelist())
    json.loads(archive.read("manifest.json"))
    project_payload = json.loads(archive.read("project.json"))
    project_name = project_payload["name"]

    project = Project(
        owner_id=owner_id,
        name=project_name,
        description=project_payload.get("description") or "",
    )
    db.add(project)
    db.flush()

    table_index = []
    if "tables/index.json" in names:
        table_index = json.loads(archive.read("tables/index.json"))
    if not isinstance(table_index, list):
        raise ValueError("Bundle table index is invalid")

    old_to_new_table_ids: dict[int, int] = {}
    restored_tables = 0
    for item in table_index:
        if not isinstance(item, dict):
            raise ValueError("Bundle table index entry is invalid")
        old_id = item.get("id")
        path = item.get("path")
        if not isinstance(old_id, int) or not isinstance(path, str) or path not in names:
            raise ValueError("Bundle table entry is invalid")
        table_payload = json.loads(archive.read(path))
        table = DataTable(
            project_id=project.id,
            name=table_payload["name"],
            kind=table_payload["kind"],
            columns=table_payload["columns"],
            rows=table_payload["rows"],
            graph_export_defaults=table_payload.get("graph_export_defaults"),
            graph_settings=table_payload.get("graph_settings"),
            volcano_graph_settings=table_payload.get("volcano_graph_settings"),
            roc_graph_settings=table_payload.get("roc_graph_settings"),
            bland_altman_graph_settings=table_payload.get("bland_altman_graph_settings"),
        )
        db.add(table)
        db.flush()
        old_to_new_table_ids[old_id] = table.id
        restored_tables += 1

        analysis_path = f"analyses/{old_id}.json"
        if analysis_path in names:
            analyses = json.loads(archive.read(analysis_path))
            if not isinstance(analyses, list):
                raise ValueError("Bundle analysis payload is invalid")
            for analysis in analyses:
                db.add(
                    SavedAnalysis(
                        table_id=table.id,
                        analysis_key=analysis["analysis_key"],
                        title=analysis.get("title"),
                        params=analysis["params"],
                        result=analysis["result"],
                        summary=analysis.get("summary", ""),
                        table_fingerprint=analysis.get("table_fingerprint"),
                        pinned=bool(analysis.get("pinned", False)),
                        version=analysis.get("version", 1),
                    )
                )

    if "custom_equations.json" in names:
        equations = json.loads(archive.read("custom_equations.json"))
        if not isinstance(equations, list):
            raise ValueError("Bundle custom equations payload is invalid")
        for equation in equations:
            db.add(
                SavedCustomEquation(
                    project_id=project.id,
                    name=equation["name"],
                    expression=equation["expression"],
                    parameters=equation["parameters"],
                )
            )

    # Verify restored counts and stored values before committing.
    # Verify restored counts and stored values against the bundle.
    restored_table_rows = list(
        db.scalars(select(DataTable).where(DataTable.project_id == project.id)).all()
    )
    if len(restored_table_rows) != restored_tables:
        raise ValueError("Bundle restore verification failed: table count")
    restored_equation_count = db.scalar(
        select(func.count()).select_from(SavedCustomEquation).where(
            SavedCustomEquation.project_id == project.id
        )
    )
    restored_analysis_count = db.scalar(
        select(func.count()).select_from(SavedAnalysis).where(
            SavedAnalysis.table_id.in_(list(old_to_new_table_ids.values()) or [0])
        )
    )
    expected_equation_count = len(
        json.loads(archive.read("custom_equations.json"))
    ) if "custom_equations.json" in names else 0
    expected_analysis_count = 0
    for item in table_index:
        analysis_path = f"analyses/{item['id']}.json"
        if analysis_path in names:
            expected_analysis_count += len(json.loads(archive.read(analysis_path)))
    if restored_equation_count != expected_equation_count:
        raise ValueError("Bundle restore verification failed: equation count")
    if restored_analysis_count != expected_analysis_count:
        raise ValueError("Bundle restore verification failed: analysis count")

    # Verify table values.
    for item in table_index:
        path = item["path"]
        payload = json.loads(archive.read(path))
        restored = db.scalar(
            select(DataTable).where(
                DataTable.project_id == project.id, DataTable.name == payload["name"]
            )
        )
        values_match = (
            restored is not None
            and restored.columns == payload["columns"]
            and restored.rows == payload["rows"]
            and restored.graph_export_defaults == payload.get("graph_export_defaults")
            and restored.graph_settings == payload.get("graph_settings")
            and restored.volcano_graph_settings == payload.get("volcano_graph_settings")
            and restored.roc_graph_settings == payload.get("roc_graph_settings")
            and restored.bland_altman_graph_settings
            == payload.get("bland_altman_graph_settings")
        )
        if not values_match:
            raise ValueError("Bundle restore verification failed: table values")

    db.commit()
    db.refresh(project)
    return project