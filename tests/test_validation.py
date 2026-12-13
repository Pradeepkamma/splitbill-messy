"""Error handling from SPEC.md: a missing group is 404; bad input is 400 or 422, never 500."""

import pytest

REFUSED = (400, 422)


@pytest.mark.parametrize(
    "path",
    [
        "/groups/999",
        "/groups/999/settlement",
        "/groups/999/summary",
        "/groups/0/settlement",
        "/groups/-1/settlement",
        "/groups/99999999999999999999/settlement",
    ],
)
def test_missing_group_is_404(client, path):
    assert client.get(path).status_code == 404


def test_expense_for_missing_group_is_404(client):
    response = client.post(
        "/groups/999/expenses", json={"payer": "Asha", "amount": "10.00", "description": "x"}
    )
    assert response.status_code == 404


@pytest.mark.parametrize(
    "body",
    [
        {"name": "", "participants": ["Asha"]},
        {"name": "   ", "participants": ["Asha"]},
        {"participants": ["Asha"]},
        {"name": 5, "participants": ["Asha"]},
        {"name": "Trip"},
        {"name": "Trip", "participants": []},
        {"name": "Trip", "participants": "Asha"},
        {"name": "Trip", "participants": ["Asha", ""]},
        {"name": "Trip", "participants": ["Asha", "  "]},
        {"name": "Trip", "participants": ["Asha", 7]},
        {"name": "Trip", "participants": ["Asha", "Asha"]},
    ],
)
def test_invalid_group_is_refused(client, body):
    assert client.post("/groups", json=body).status_code in REFUSED


def test_body_that_is_not_an_object_is_refused(client):
    assert client.post("/groups", json=["Asha"]).status_code in REFUSED


@pytest.mark.parametrize(
    "changes",
    [
        {"payer": "Zed"},
        {"payer": ""},
        {"payer": None},
        {"payer": "asha"},
        {"participants": ["Zed"]},
        {"participants": ["Dev", "Zed"]},
        {"participants": []},
        {"participants": "Dev"},
        {"participants": [None]},
        {"participants": ["Dev", "Dev"]},
        {"description": 5},
    ],
)
def test_invalid_expense_is_refused_and_not_stored(client, group, transfers, changes):
    gid = group()
    body = {"payer": "Asha", "amount": "30.00", "description": "x", **changes}
    assert client.post(f"/groups/{gid}/expenses", json=body).status_code in REFUSED
    assert transfers(gid) == []


@pytest.mark.parametrize("missing", ["payer", "amount"])
def test_expense_missing_a_required_field_is_refused(client, group, missing):
    gid = group()
    body = {"payer": "Asha", "amount": "30.00", "description": "x"}
    del body[missing]
    assert client.post(f"/groups/{gid}/expenses", json=body).status_code in REFUSED


@pytest.mark.parametrize(
    "amount",
    [
        "abc",
        "",
        "   ",
        "-5.00",
        "0",
        "0.00",
        "0.001",
        "100.999",
        "nan",
        "NaN",
        "inf",
        "Infinity",
        "1e3",
        "1_000",
        "1Rs00",
        "12,50",
        True,
        False,
        None,
        [],
        {},
        -5,
        0,
        0.001,
    ],
)
def test_bad_amount_is_refused_and_not_stored(client, group, transfers, amount):
    gid = group()
    body = {"payer": "Asha", "amount": amount, "description": "x", "participants": ["Dev"]}
    response = client.post(f"/groups/{gid}/expenses", json=body)
    assert response.status_code in REFUSED
    assert transfers(gid) == []


@pytest.mark.parametrize("token", ["NaN", "Infinity", "-Infinity", "1e400"])
def test_non_finite_json_number_is_refused(client, group, transfers, token):
    # Python's JSON parser turns these into float nan/inf.
    # They once poisoned or hung the settlement.
    gid = group()
    content = '{"payer": "Asha", "amount": %s, "description": "x", "participants": ["Dev"]}' % token
    response = client.post(
        f"/groups/{gid}/expenses", content=content, headers={"content-type": "application/json"}
    )
    assert response.status_code in REFUSED
    assert transfers(gid) == []


@pytest.mark.parametrize(
    "amount, stored",
    [
        ("100.00", "100.00"),
        ("100", "100.00"),
        ("100.5", "100.50"),
        (" 75.25 ", "75.25"),
        ("0.01", "0.01"),
        (100, "100.00"),
        (12.5, "12.50"),
    ],
)
def test_valid_amount_is_stored_with_two_decimals(group, spend, amount, stored):
    gid = group()
    assert spend(gid, "Asha", amount)["amount"] == stored


def test_refusal_explains_itself(client, group):
    gid = group()
    response = client.post(
        f"/groups/{gid}/expenses", json={"payer": "Zed", "amount": "1.00", "description": "x"}
    )
    assert response.status_code == 422
    assert "payer" in response.json()["detail"]
