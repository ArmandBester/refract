from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.db.base import Base
from app.db.session import create_engine_from_url
from app.main import create_app


def test_spa_fallback_and_assets(tmp_path: Path) -> None:
    static = tmp_path / "static"
    (static / "assets").mkdir(parents=True)
    (static / "index.html").write_text("<html><body>Refract</body></html>", encoding="utf-8")
    (static / "assets" / "app.js").write_text("console.log('refract');", encoding="utf-8")

    settings = Settings(
        auth_mode="single_user",
        database_url=f"sqlite:///{tmp_path / 'spa.db'}",
        static_dir=str(static),
    )
    engine = create_engine_from_url(settings.database_url)
    Base.metadata.create_all(engine)
    engine.dispose()

    with TestClient(create_app(settings)) as client:
        root = client.get("/")
        assert root.status_code == 200
        assert "Refract" in root.text

        deep_link = client.get("/projects/1")
        assert deep_link.status_code == 200
        assert "Refract" in deep_link.text

        asset = client.get("/assets/app.js")
        assert asset.status_code == 200
        assert "console.log" in asset.text

        missing_api = client.get("/api/unknown")
        assert missing_api.status_code == 404
