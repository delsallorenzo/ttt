import time

from collect import init_db, write_samples
from cli import run_cli


def seed(db, idle_samples=0, active_samples=0):
    init_db(db)
    now = int(time.time())
    rows = [{"ts": now, "is_idle": 1, "app_name": "Dia", "kind": "browser",
             "domain": "youtube.com", "success": "ok"} for _ in range(idle_samples)]
    rows += [{"ts": now, "is_idle": 0, "app_name": "Dia", "kind": "browser",
              "domain": "github.com", "success": "ok"} for _ in range(active_samples)]
    write_samples(db, rows)


def test_daily_totals_seed_db(tmp_path):
    db = str(tmp_path / "t.db")
    seed(db, idle_samples=10, active_samples=20)  # 20*5s = 100s
    out = run_cli(["daily"], db=db)
    assert "2m" in out  # 20*5s = 100s -> arrotondato ai minuti


def test_period_dates_full_bounds():
    import datetime as dt
    from cli import period_dates
    wed = time.mktime((2026, 11, 25, 15, 0, 0, -1, -1, -1))  # mercoledi'
    assert dt.date(2026, 11, 25).weekday() == 2
    assert period_dates("daily", wed) == ("2026-11-25", "2026-11-25")
    assert period_dates("daily", wed, -1) == ("2026-11-24", "2026-11-24")
    assert period_dates("weekly", wed) == ("2026-11-23", "2026-11-29")
    assert period_dates("weekly", wed, -1) == ("2026-11-16", "2026-11-22")
    assert period_dates("monthly", wed) == ("2026-11-01", "2026-11-30")
    assert period_dates("monthly", wed, 1 - 12) == ("2025-12-01", "2025-12-31")


def test_json_output(tmp_path, monkeypatch):
    import json
    import cli
    (tmp_path / "containers.yaml").write_text("work:\n  - {type: domain, value: github.com}\n")
    monkeypatch.setattr(cli, "BASE", str(tmp_path))
    db = str(tmp_path / "j.db")
    seed(db, active_samples=12)
    d = json.loads(run_cli(["daily", "--json"], db=db))
    assert set(d) == {"label", "from", "to", "total", "containers", "items", "other_name"}
    assert d["from"] == d["to"] == time.strftime("%Y-%m-%d")
    assert d["containers"] == [{"name": "work", "secs": 60, "group": "", "archived": ""},
                               {"name": "other", "secs": 0, "group": "", "archived": ""},
                               {"name": "ignored", "secs": 0, "group": "", "archived": ""}]
    assert d["items"] == [{"kind": "site", "value": "github.com", "container": "work",
                           "secs": 60, "override": False, "app": "github.com"}]
    y = json.loads(run_cli(["daily", "--json", "--offset", "-1"], db=db))
    assert y["total"] == 0 and y["from"] < d["from"]
    assert "error" in json.loads(run_cli(["daily", "--json"], db=str(tmp_path / "no.db")))


def test_cli_move_period_and_always(tmp_path, monkeypatch):
    import cli
    from overrides import load_overrides
    (tmp_path / "containers.yaml").write_text("")
    monkeypatch.setattr(cli, "BASE", str(tmp_path))
    out = run_cli(["move", "app", "Adobe Photoshop 2027", "work",
                   "--from", "2026-11-24", "--to", "2026-11-24"])
    assert out == "moved Adobe Photoshop 2027 to 'work' for 2026-11-24"
    assert load_overrides(str(tmp_path / "overrides.yaml"))[0]["value"] == "Adobe Photoshop 2027"
    assert "moved" in run_cli(["move", "app", "Adobe Photoshop 2027", "work", "--always"])
    assert load_overrides(str(tmp_path / "overrides.yaml")) == []
    assert "work" in (tmp_path / "containers.yaml").read_text()
    assert "restored" in run_cli(["undo"])


def test_cli_move_usage(tmp_path, monkeypatch):
    import cli
    monkeypatch.setattr(cli, "BASE", str(tmp_path))
    assert run_cli(["move", "site", "x.com", "work"]).startswith("usage: ttt move")
    assert run_cli(["move", "site"]).startswith("usage: ttt move")


def test_json_container_order_stable(tmp_path, monkeypatch):
    import json
    import cli
    (tmp_path / "containers.yaml").write_text(
        "b:\n  - {type: domain, value: nothing.com}\na:\n  - {type: domain, value: github.com}\n")
    monkeypatch.setattr(cli, "BASE", str(tmp_path))
    db = str(tmp_path / "o.db")
    seed(db, active_samples=12)
    d = json.loads(run_cli(["daily", "--json"], db=db))
    assert [c["name"] for c in d["containers"]] == ["b", "a", "other", "ignored"]


def test_containers_new_creates_empty(tmp_path, monkeypatch):
    import cli
    (tmp_path / "containers.yaml").write_text("a:\n  - {type: domain, value: x.com}\n")
    monkeypatch.setattr(cli, "BASE", str(tmp_path))
    assert run_cli(["containers", "new", "client-b"]) == "created container 'client-b'"
    assert cli.load_simple_yaml(str(tmp_path / "containers.yaml")) == {
        "a": [{"type": "domain", "value": "x.com"}], "client-b": []}
    assert "exists" in run_cli(["containers", "new", "a"])
    for bad in ("other", "ignored", "a:b", ""):
        assert "invalid" in run_cli(["containers", "new", bad])
    assert "restored" in run_cli(["undo"])
    assert "client-b" not in (tmp_path / "containers.yaml").read_text()
