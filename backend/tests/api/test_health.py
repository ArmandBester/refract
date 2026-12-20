from __future__ import annotations

from collections.abc import Callable

from fastapi.testclient import TestClient


def test_health_single_user(app_factory: Callable[..., TestClient]) -> None:
    with app_factory("single_user") as client:
        response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "auth_mode": "single_user", "database": "ok"}


def test_health_multi_user(app_factory: Callable[..., TestClient]) -> None:
    with app_factory("multi_user") as client:
        response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "auth_mode": "multi_user", "database": "ok"}
