from __future__ import annotations

import hashlib
import io
import json
import zipfile
from typing import Any

from sqlalchemy import select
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
            info.external_attr = 0o600 << 16
            zf.writestr(info, entries[name])
    return buffer.getvalue()