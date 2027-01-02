from __future__ import annotations

import pytest


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _create_project(client) -> int:
    response = client.post("/api/projects", json={"name": "Experiment"})
    assert response.status_code == 201
    return int(response.json()["id"])


def test_power_ttest_endpoint(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        response = client.post(
            f"/api/projects/{project_id}/power/t-test",
            json={
                "test_type": "two_sample",
                "alternative": "two_sided",
                "alpha": 0.05,
                "effect_size": 0.5,
                "power": 0.8,
                "strict": False,
            },
        )
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["solved_for"] == "n"
        assert abs(data["n"] - 63.7657637142739) < 1e-6


def test_power_chisq_endpoint(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        response = client.post(
            f"/api/projects/{project_id}/power/chi-square",
            json={
                "effect_size": 0.3,
                "df": 1,
                "alpha": 0.05,
                "power": 0.8,
            },
        )
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["solved_for"] == "n"
        assert abs(data["n"] - 87.209561256713) < 1e-4


def test_power_anova_endpoint(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        response = client.post(
            f"/api/projects/{project_id}/power/anova",
            json={
                "groups": 3,
                "effect_size": 0.5,
                "alpha": 0.05,
                "power": 0.8,
            },
        )
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["solved_for"] == "n"
        assert abs(data["n"] - 20.3020509945454) < 1e-4


def test_power_corr_endpoint(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        response = client.post(
            f"/api/projects/{project_id}/power/correlation",
            json={
                "effect_size": 0.3,
                "alternative": "two_sided",
                "alpha": 0.05,
                "power": 0.8,
            },
        )
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["solved_for"] == "n"
        assert abs(data["n"] - 84.0736397822877) < 1e-4
