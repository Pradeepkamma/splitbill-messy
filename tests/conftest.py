import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client(tmp_path, monkeypatch):
    """A client on a fresh database file. The db module reads SPLITBILL_DB on every call."""
    monkeypatch.setenv("SPLITBILL_DB", str(tmp_path / "test.db"))
    monkeypatch.delenv("CURRENCY", raising=False)
    return TestClient(create_app())


@pytest.fixture
def group(client):
    def create(participants=("Dev", "Rhea", "Asha"), name="Friday dinner"):
        response = client.post("/groups", json={"name": name, "participants": list(participants)})
        assert response.status_code == 201, response.text
        return response.json()["id"]

    return create


@pytest.fixture
def spend(client):
    def add(group_id, payer, amount, participants=None, description="dinner"):
        body = {"payer": payer, "amount": amount, "description": description}
        if participants is not None:
            body["participants"] = list(participants)
        response = client.post(f"/groups/{group_id}/expenses", json=body)
        assert response.status_code == 201, response.text
        return response.json()

    return add


@pytest.fixture
def transfers(client):
    def read(group_id):
        response = client.get(f"/groups/{group_id}/settlement")
        assert response.status_code == 200, response.text
        return [(item["from"], item["to"], item["amount"]) for item in response.json()["transfers"]]

    return read
