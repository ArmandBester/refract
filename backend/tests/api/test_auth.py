from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import update

from app.models import AuthSession


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def test_single_user_lands_authenticated(app_factory) -> None:
    with app_factory("single_user") as client:
        me = client.get("/api/auth/me")
        assert me.status_code == 200
        body = me.json()
        assert body["mode"] == "single_user"
        assert body["user"]["username"] == "local"
        assert body["user"]["id"] == 1


def test_single_user_disables_register_and_login(app_factory) -> None:
    with app_factory("single_user") as client:
        register = client.post(
            "/api/auth/register", json={"username": "alice", "password": "password123"}
        )
        login = client.post(
            "/api/auth/login", json={"username": "alice", "password": "password123"}
        )
    assert register.status_code == 403
    assert login.status_code == 403


def test_multi_user_requires_authentication(app_factory) -> None:
    with app_factory("multi_user") as client:
        assert client.get("/api/auth/me").status_code == 401
        assert client.get("/api/projects").status_code == 401
        assert client.post("/api/projects", json={"name": "P"}).status_code == 401


def test_multi_user_register_login_logout(app_factory) -> None:
    with app_factory("multi_user") as client:
        register = client.post(
            "/api/auth/register", json={"username": "alice", "password": "password123"}
        )
        assert register.status_code == 201
        assert register.json()["username"] == "alice"
        assert "password" not in register.json()

        duplicate = client.post(
            "/api/auth/register", json={"username": "alice", "password": "password123"}
        )
        assert duplicate.status_code == 409

        bad_login = client.post(
            "/api/auth/login", json={"username": "alice", "password": "wrongpass"}
        )
        assert bad_login.status_code == 401

        login = client.post(
            "/api/auth/login", json={"username": "alice", "password": "password123"}
        )
        assert login.status_code == 200
        assert "refract_session" in login.cookies

        me = client.get("/api/auth/me")
        assert me.status_code == 200
        assert me.json()["mode"] == "multi_user"
        assert me.json()["user"]["username"] == "alice"

        logout = client.post("/api/auth/logout")
        assert logout.status_code == 204
        assert client.get("/api/auth/me").status_code == 401


def test_register_validates_input(app_factory) -> None:
    with app_factory("multi_user") as client:
        short_password = client.post(
            "/api/auth/register", json={"username": "alice", "password": "short"}
        )
        bad_username = client.post(
            "/api/auth/register", json={"username": "a b", "password": "password123"}
        )
    assert short_password.status_code == 422
    assert bad_username.status_code == 422


def test_cross_origin_mutation_rejected_in_multi_user(app_factory) -> None:
    with app_factory("multi_user") as client:
        response = client.post(
            "/api/auth/register",
            json={"username": "alice", "password": "password123"},
            headers={"Origin": "https://evil.example"},
        )
    assert response.status_code == 403


def test_expired_session_rejected(app_factory) -> None:
    with app_factory("multi_user", session_ttl_hours=1) as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        with client.app.state.session_factory() as db:
            db.execute(
                update(AuthSession).values(expires_at=datetime.now(UTC) - timedelta(hours=1))
            )
            db.commit()
        assert client.get("/api/auth/me").status_code == 401
