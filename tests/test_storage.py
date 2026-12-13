"""Storage: names stored as given, parameterized SQL, and transactions that close and roll back."""

import sqlite3

import pytest

from app import db


def test_create_group_returns_exactly_id_name_and_participants(client):
    response = client.post(
        "/groups", json={"name": "Friday dinner", "participants": ["Dev", "Rhea", "Asha"]}
    )
    assert response.status_code == 201
    body = response.json()
    assert body == {
        "id": body["id"],
        "name": "Friday dinner",
        "participants": ["Dev", "Rhea", "Asha"],
    }
    assert isinstance(body["id"], int)
    assert client.get(f"/groups/{body['id']}").json() == body


def test_settlement_transfers_have_exactly_from_to_amount(client, group, spend):
    gid = group()
    spend(gid, "Asha", "100.00")
    assert client.get(f"/groups/{gid}/settlement").json() == {
        "transfers": [
            {"from": "Dev", "to": "Asha", "amount": "34.00"},
            {"from": "Rhea", "to": "Asha", "amount": "33.00"},
        ]
    }


def test_apostrophes_round_trip(client, group, spend, transfers):
    gid = group(["O'Brien", "Asha"], name="Asha's birthday")
    assert client.get(f"/groups/{gid}").json() == {
        "id": gid,
        "name": "Asha's birthday",
        "participants": ["O'Brien", "Asha"],
    }
    expense = spend(gid, "O'Brien", "10.00", description="Domino's")
    assert expense["description"] == "Domino's"
    assert transfers(gid) == [("Asha", "O'Brien", "5.00")]


def test_names_are_stored_exactly_as_given(client, group):
    people = ["Zoë", "D'Souza", 'Rhea "R"', "Dev; DROP TABLE members; --"]
    gid = group(people)
    assert client.get(f"/groups/{gid}").json()["participants"] == people


def test_surrounding_spaces_in_names_are_kept(client, group, spend):
    # SPEC.md: names are stored as given. The old code silently trimmed them.
    gid = group(["Asha ", " Dev"], name="  Trip ")
    assert client.get(f"/groups/{gid}").json()["name"] == "  Trip "
    assert client.get(f"/groups/{gid}").json()["participants"] == ["Asha ", " Dev"]
    assert spend(gid, "Asha ", "10.00")["payer"] == "Asha "


def test_sql_in_a_name_cannot_touch_another_group(client, group):
    victim = group(["Asha", "Dev"])
    evil = f"x', 0), ({victim}, 'Mallory', 9) --"
    attacker = group([evil])
    assert client.get(f"/groups/{victim}").json()["participants"] == ["Asha", "Dev"]
    assert client.get(f"/groups/{attacker}").json()["participants"] == [evil]


def test_failed_group_insert_rolls_back_and_releases_the_lock(client):
    with pytest.raises(sqlite3.Error):
        db.insert_group("Broken", ["Asha", object()])
    assert db.get_group(1) is None
    # Before the fix, the abandoned write transaction kept the file locked,
    # so this raised "database is locked".
    gid = db.insert_group("Next", ["Asha"])
    assert db.get_group(gid) == {"id": gid, "name": "Next", "participants": ["Asha"]}


def test_failed_expense_insert_leaves_no_partial_expense(client, group):
    gid = group()
    with pytest.raises(sqlite3.Error):
        db.insert_expense(gid, "Asha", "10.00", "x", ["Dev", object()])
    assert db.list_expenses(gid) == []


def test_connection_is_closed_after_use(client):
    with db.connection() as conn:
        conn.execute("SELECT 1")
    with pytest.raises(sqlite3.ProgrammingError):
        conn.execute("SELECT 1")


def test_connection_rolls_back_on_error(client):
    with pytest.raises(RuntimeError), db.connection() as conn:
        conn.execute("INSERT INTO groups (name) VALUES (?)", ("ghost",))
        raise RuntimeError("boom")
    with db.connection() as conn:
        assert conn.execute("SELECT count(*) FROM groups").fetchone()[0] == 0


def test_connection_is_closed_when_the_database_file_is_unreadable(tmp_path, monkeypatch):
    corrupt = tmp_path / "corrupt.db"
    corrupt.write_bytes(b"this is not a sqlite database " * 20)
    monkeypatch.setenv("SPLITBILL_DB", str(corrupt))
    opened = []
    real_connect = sqlite3.connect

    def recording_connect(*args, **kwargs):
        opened.append(real_connect(*args, **kwargs))
        return opened[-1]

    monkeypatch.setattr(db.sqlite3, "connect", recording_connect)
    with pytest.raises(sqlite3.DatabaseError):
        db.get_conn()
    assert len(opened) == 1
    with pytest.raises(sqlite3.ProgrammingError):
        opened[0].execute("SELECT 1")


@pytest.mark.parametrize(
    "extra, stored", [({}, ""), ({"description": None}, ""), ({"description": "  cab "}, "cab")]
)
def test_description_is_optional_and_trimmed(client, group, extra, stored):
    gid = group()
    body = {"payer": "Asha", "amount": "50.00", **extra}
    response = client.post(f"/groups/{gid}/expenses", json=body)
    assert response.status_code == 201
    assert response.json()["description"] == stored
    assert [item["description"] for item in db.list_expenses(gid)] == [stored]


def test_expenses_keep_participant_order(client, group, spend):
    gid = group()
    spend(gid, "Asha", "9.00", ["Rhea", "Asha", "Dev"])
    spend(gid, "Dev", "3.00")
    expenses = db.list_expenses(gid)
    assert [item["participants"] for item in expenses] == [
        ["Rhea", "Asha", "Dev"],
        ["Dev", "Rhea", "Asha"],
    ]
    assert [item["amount"] for item in expenses] == ["9.00", "3.00"]


def test_expenses_are_listed_per_group(client, group, spend):
    first, second = group(), group(["Asha", "Dev"])
    spend(first, "Asha", "9.00")
    spend(second, "Dev", "4.00")
    assert [item["payer"] for item in db.list_expenses(second)] == ["Dev"]
