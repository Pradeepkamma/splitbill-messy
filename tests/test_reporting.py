"""The summary endpoint and the demo script, which both print the settlement."""

import runpy
import tempfile

from app import demo


def test_summary_lists_transfers_in_rupees(client, group, spend):
    gid = group()
    spend(gid, "Asha", "100.00")
    response = client.get(f"/groups/{gid}/summary")
    assert response.status_code == 200
    assert response.json() == {
        "summary": "Friday dinner | Dev pays Asha Rs 34.00 | Rhea pays Asha Rs 33.00"
    }


def test_summary_for_a_settled_group(client, group):
    gid = group()
    assert client.get(f"/groups/{gid}/summary").json() == {"summary": "Friday dinner is settled"}


def test_demo_prints_the_spec_settlement(tmp_path, monkeypatch, capsys):
    # demo.main() overwrites SPLITBILL_DB. Setting it here first makes monkeypatch
    # restore the original value afterwards.
    monkeypatch.setenv("SPLITBILL_DB", str(tmp_path / "unused.db"))
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    demo.main()
    out = capsys.readouterr().out
    assert "Dev pays Asha ₹34.00" in out
    assert "Rhea pays Asha ₹33.00" in out


def test_demo_runs_as_a_module(tmp_path, monkeypatch, capsys):
    # The README's `python -m app.demo` path.
    monkeypatch.setenv("SPLITBILL_DB", str(tmp_path / "unused.db"))
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    runpy.run_module("app.demo", run_name="__main__")
    assert "Dev pays Asha ₹34.00" in capsys.readouterr().out
