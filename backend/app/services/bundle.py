from __future__ import annotations

import hashlib
import io
import json
import zipfile
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.custom_equation import SavedCustomEquation
from app.models.layout import Layout
from app.models.project import Project
from app.models.saved_analysis import SavedAnalysis
from app.models.table import DataTable

# Fixed timestamp for deterministic zip output.
_FIXED_ZIP_TIME = (1980, 1, 1, 0, 0, 0)

# Maximum size of a bundle that can be restored, in bytes.
MAX_BUNDLE_BYTES = 50 * 1024 * 1024


def _dump(value: Any) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _open_archive(data: bytes) -> zipfile.ZipFile:
    try:
        return zipfile.ZipFile(io.BytesIO(data))
    except (zipfile.BadZipFile, OSError) as exc:
        raise ValueError("Bundle is not a valid zip file") from exc


def _read_json(archive: zipfile.ZipFile, path: str) -> Any:
    try:
        return json.loads(archive.read(path))
    except (json.JSONDecodeError, OSError, KeyError) as exc:
        raise ValueError(f"Bundle contains invalid JSON: {path}") from exc


def _load_bundle(data: bytes) -> dict[str, Any]:
    """Validate and parse a bundle into memory."""
    if len(data) > MAX_BUNDLE_BYTES:
        raise ValueError(
            "Bundle is larger than 50 MB (too large: exceeds the maximum restore size limit)"
        )
    archive = _open_archive(data)
    try:
        names = set(archive.namelist())
        if "manifest.json" not in names or "project.json" not in names:
            raise ValueError("Bundle is missing required files")

        manifest = _read_json(archive, "manifest.json")
        project_payload = _read_json(archive, "project.json")

        if not isinstance(manifest, dict) or manifest.get("format") != "refract-bundle":
            raise ValueError("Bundle manifest is invalid")

        for entry in manifest.get("files", []):
            if not isinstance(entry, dict):
                raise ValueError("Bundle manifest entry is invalid")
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

        table_index: list[Any] = []
        if "tables/index.json" in names:
            table_index = _read_json(archive, "tables/index.json")
        if not isinstance(table_index, list):
            raise ValueError("Bundle table index is invalid")

        table_payloads: dict[Any, dict[str, Any]] = {}
        analysis_payloads: dict[Any, list[dict[str, Any]]] = {}
        analysis_count = 0
        for item in table_index:
            if not isinstance(item, dict):
                raise ValueError("Bundle table index entry is invalid")
            old_id = item.get("id")
            path = item.get("path")
            if not isinstance(path, str) or path not in names:
                raise ValueError("Bundle table entry is invalid")
            payload = _read_json(archive, path)
            if not isinstance(payload, dict):
                raise ValueError("Bundle table payload is invalid")
            table_payloads[old_id] = payload

            analysis_path = f"analyses/{old_id}.json"
            if analysis_path in names:
                analyses = _read_json(archive, analysis_path)
                if not isinstance(analyses, list):
                    raise ValueError("Bundle analysis payload is invalid")
                analysis_payloads[old_id] = analyses
                analysis_count += len(analyses)

        equations: list[Any] = []
        if "custom_equations.json" in names:
            equations = _read_json(archive, "custom_equations.json")
            if not isinstance(equations, list):
                raise ValueError("Bundle custom equations payload is invalid")

        layouts: list[Any] = []
        if "layouts.json" in names:
            layouts = _read_json(archive, "layouts.json")
            if not isinstance(layouts, list):
                raise ValueError("Bundle layouts payload is invalid")

        return {
            "project_name": project_name,
            "project_payload": project_payload,
            "table_index": table_index,
            "table_payloads": table_payloads,
            "analysis_payloads": analysis_payloads,
            "equations": equations,
            "layouts": layouts,
            "counts": {
                "table_count": len(table_index),
                "equation_count": len(equations),
                "analysis_count": analysis_count,
                "layout_count": len(layouts),
            },
        }
    finally:
        archive.close()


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
    layouts = list(
        db.scalars(
            select(Layout).where(Layout.project_id == project_id).order_by(Layout.id)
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
            "entry_mode": table.entry_mode or "raw",
            "summary_sd_kind": getattr(table, "summary_sd_kind", None),
            "columns": table.columns,
            "rows": table.rows,
            "graph_export_defaults": table.graph_export_defaults,
            "graph_settings": table.graph_settings,
            "volcano_graph_settings": table.volcano_graph_settings,
            "roc_graph_settings": table.roc_graph_settings,
            "bland_altman_graph_settings": table.bland_altman_graph_settings,
            "auc_graph_settings": table.auc_graph_settings,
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

    if layouts:
        layout_payload = [
            {
                "id": lay.id,
                "name": lay.name,
                "spec": lay.spec,
            }
            for lay in layouts
        ]
        entries["layouts.json"] = _dump(layout_payload)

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
    bundle = _load_bundle(data)
    counts = bundle["counts"]
    return {
        "valid": True,
        "project_name": bundle["project_name"],
        "table_count": counts["table_count"],
        "equation_count": counts["equation_count"],
        "analysis_count": counts["analysis_count"],
        "layout_count": counts["layout_count"],
    }


def restore_project_bundle(db: Session, owner_id: int, data: bytes) -> Project:
    """Restore a project from an exported bundle and verify its contents."""
    bundle = _load_bundle(data)

    project_payload = bundle["project_payload"]
    project = Project(
        owner_id=owner_id,
        name=bundle["project_name"],
        description=project_payload.get("description") or "",
    )
    db.add(project)
    db.flush()

    # Restore tables, analyses, equations using parsed payloads.
    table_index = bundle["table_index"]
    table_payloads = bundle["table_payloads"]
    analysis_payloads = bundle["analysis_payloads"]
    equations = bundle["equations"]
    layouts = bundle["layouts"]

    restored_tables: list[DataTable] = []
    old_to_new_table_ids: dict[Any, int] = {}
    restored_analysis_count = 0
    for item in table_index:
        old_id = item.get("id")
        payload = table_payloads[old_id]
        table = DataTable(
            project_id=project.id,
            name=payload["name"],
            kind=payload["kind"],
            entry_mode=payload.get("entry_mode") or "raw",
            summary_sd_kind=payload.get("summary_sd_kind"),
            columns=payload["columns"],
            rows=payload["rows"],
            graph_export_defaults=payload.get("graph_export_defaults"),
            graph_settings=payload.get("graph_settings"),
            volcano_graph_settings=payload.get("volcano_graph_settings"),
            roc_graph_settings=payload.get("roc_graph_settings"),
            bland_altman_graph_settings=payload.get("bland_altman_graph_settings"),
            auc_graph_settings=payload.get("auc_graph_settings"),
        )
        db.add(table)
        db.flush()
        restored_tables.append(table)
        old_to_new_table_ids[old_id] = table.id

        for analysis in analysis_payloads.get(old_id, []):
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
            restored_analysis_count += 1

    for equation in equations:
        db.add(
            SavedCustomEquation(
                project_id=project.id,
                name=equation["name"],
                expression=equation["expression"],
                parameters=equation["parameters"],
            )
        )

    for layout in layouts:
        spec = layout.get("spec", {})
        if isinstance(spec, dict) and isinstance(spec.get("panels"), list):
            for panel in spec["panels"]:
                if isinstance(panel, dict) and "table_id" in panel:
                    old_tid = panel["table_id"]
                    if old_tid in old_to_new_table_ids:
                        panel["table_id"] = old_to_new_table_ids[old_tid]
        db.add(
            Layout(
                project_id=project.id,
                name=layout["name"],
                spec=spec,
            )
        )

    db.flush()

    # Verify restored counts and stored values before committing.
    db_table_count = db.scalar(
        select(func.count()).select_from(DataTable).where(DataTable.project_id == project.id)
    )
    db_equation_count = db.scalar(
        select(func.count()).select_from(SavedCustomEquation).where(
            SavedCustomEquation.project_id == project.id
        )
    )
    db_analysis_count = db.scalar(
        select(func.count()).select_from(SavedAnalysis).where(
            SavedAnalysis.table_id.in_([t.id for t in restored_tables] or [0])
        )
    )
    db_layout_count = db.scalar(
        select(func.count()).select_from(Layout).where(Layout.project_id == project.id)
    )
    expected_table_count = len(table_index)
    expected_equation_count = len(equations)
    expected_analysis_count = bundle["counts"]["analysis_count"]
    expected_layout_count = len(layouts)
    if db_table_count != expected_table_count:
        raise ValueError("Bundle restore verification failed: table count")
    if db_equation_count != expected_equation_count:
        raise ValueError("Bundle restore verification failed: equation count")
    if db_analysis_count != expected_analysis_count:
        raise ValueError("Bundle restore verification failed: analysis count")
    if db_layout_count != expected_layout_count:
        raise ValueError("Bundle restore verification failed: layout count")

    for item, restored in zip(table_index, restored_tables, strict=True):
        old_id = item.get("id")
        payload = table_payloads[old_id]
        values_match = (
            restored.columns == payload["columns"]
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