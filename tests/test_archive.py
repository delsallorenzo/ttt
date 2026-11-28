"""Archivio, nome di other, rename ed export CSV."""
import csv
import io
import json

from match import apply_rules
from test_overrides import _c, _day, _seed

Y = "acme:\n  - {type: domain, value: acme.com}\nbeta:\n  - {type: domain, value: beta.com}\n"


def test_archived_rules_stop_from_that_day():
    prj = {"acme": [{"type": "domain", "value": "acme.com"},
                    {"type": "archived", "value": "2026-11-24"}]}
    s = {"domain": "acme.com"}
    assert apply_rules(dict(s, day="2026-11-23"), {}, prj)[0] == "acme"
    assert apply_rules(dict(s, day="2026-11-24"), {}, prj)[0] == "other"
    assert apply_rules(s, {}, prj)[0] == "acme"  # senza giorno: come prima


def test_archive_cli_and_summary(tmp_path):
    from cli import containers_cmd, load_simple_yaml
    p = _c(tmp_path, Y)
    assert containers_cmd(["archive", "acme"], p).startswith("archived acme")
    rules = load_simple_yaml(p)["acme"]
    assert rules[-1]["type"] == "archived"
    db = str(tmp_path / "a.db")
    _seed(db, "2020-01-01", domain="acme.com")  # prima: resta in acme
    _seed(db, "2099-01-01", domain="acme.com")  # dopo: other
    assert ("acme", 60) in _day(db, "2020-01-01", load_simple_yaml(p), [])["containers"]
    assert ("other", 60) in _day(db, "2099-01-01", load_simple_yaml(p), [])["containers"]
    assert containers_cmd(["unarchive", "acme"], p) == "acme is active again"
    assert ("acme", 60) in _day(db, "2099-01-01", load_simple_yaml(p), [])["containers"]
    assert containers_cmd(["archive", "other"], p).startswith("can't")


def test_other_label_and_rename(tmp_path):
    from cli import containers_cmd, load_simple_yaml, other_name
    p = _c(tmp_path, Y)
    assert other_name(load_simple_yaml(p)) == "general"
    assert containers_cmd(["rename", "other", "misc"], p) == "other is now called 'misc'"
    assert other_name(load_simple_yaml(p)) == "misc"
    assert containers_cmd(["rename", "acme", "acme2"], p) == "renamed 'acme' to 'acme2' (1 rules)"
    assert "acme2" in load_simple_yaml(p)
    for bad in (["rename", "acme2", "beta"], ["rename", "acme2", "a:b"], ["rename", "nope", "x"]):
        assert containers_cmd(bad, p).startswith(("can't", "no container", "invalid"))


def test_json_archived_and_other_name(tmp_path, monkeypatch):
    import cli
    from test_cli import seed
    (tmp_path / "containers.yaml").write_text(Y)
    monkeypatch.setattr(cli, "BASE", str(tmp_path))
    cli.containers_cmd(["archive", "beta"])
    db = str(tmp_path / "j.db")
    seed(db, active_samples=1)
    d = json.loads(cli.run_cli(["daily", "--json"], db=db))
    assert d["other_name"] == "general"
    arch = {c["name"]: c["archived"] for c in d["containers"]}
    assert arch["acme"] == "" and len(arch["beta"]) == 10


def test_export_csv(tmp_path, monkeypatch):
    import cli
    (tmp_path / "containers.yaml").write_text(Y + "gamma:\n  - {type: domain, value: g.com}\n"
                                              "  - {type: group, value: acme}\n")
    monkeypatch.setattr(cli, "BASE", str(tmp_path))
    db = str(tmp_path / "e.db")
    _seed(db, "2026-11-23", n=12, domain="acme.com", title="Home")
    _seed(db, "2026-11-24", n=6, domain="acme.com")
    _seed(db, "2026-11-24", n=24, domain="g.com")
    _seed(db, "2026-11-24", n=12, domain="beta.com")
    out = cli.run_cli(["export", "acme", "--from", "2026-11-23", "--to", "2026-11-24"], db=db)
    rows = list(csv.DictReader(io.StringIO(out)))
    assert [(r["date"], r["container"], r["kind"], r["item"], r["minutes"]) for r in rows] == [
        ("2026-11-23", "acme", "site", "acme.com", "1.0"),
        ("2026-11-24", "acme", "site", "acme.com", "0.5"),
        ("2026-11-24", "gamma", "site", "g.com", "2.0")]  # capogruppo: anche i membri
    assert cli.run_cli(["export", "nope"], db=db).startswith("no container")
    assert len(list(csv.DictReader(io.StringIO(cli.run_cli(["export", "acme"], db=db))))) == 3  # tutto
