from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def test_spa_fallback_and_assets(tmp_path: Path, app_factory) -> None:
    static = tmp_path / "static"
    (static / "assets").mkdir(parents=True)
    (static / "index.html").write_text("<html><body>Refract</body></html>", encoding="utf-8")
    (static / "assets" / "app.js").write_text("console.log('refract');", encoding="utf-8")

    with app_factory("single_user") as client:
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
