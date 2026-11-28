"""File dentro le app: nome dal titolo finestra, eccezioni e regole per file."""
from test_overrides import _c, _day, _seed

AE = "After Effects"
AEP = "Adobe After Effects 2026 - /Users/l/Dropbox/work/acme/design/acme-portfolio.aep"


def test_doc_name():
    from overrides import doc_name
    assert doc_name(AE, AEP + " *") == "acme-portfolio.aep"
    assert doc_name(AE, AEP) == "acme-portfolio.aep"
    assert doc_name(AE, "Adobe After Effects 2026 - Untitled Project *") == "Untitled Project"
    assert doc_name(AE, "After Effects") == ""
    assert doc_name(AE, "") == "" and doc_name(AE, None) == ""
    assert doc_name("Obsidian", "Acme-Portfolio - obsidian-vault - Obsidian 1.15.0") == "Acme-Portfolio"
    assert doc_name("Adobe Photoshop 2027", "a.psd @ 66.7% (RGB/8)") == "a.psd"
    assert doc_name("Adobe Illustrator 2027", "n.ai* @ 66,67 % (RGB/Preview)") == "n.ai"
    assert doc_name("Figma", "Blue Fern") == "Blue Fern"
    assert doc_name("Adobe Photoshop 2027", "Adobe Photoshop") == ""  # nome app senza versione
    assert doc_name("Zed", "base-cards.css — base-cards.css") == "base-cards.css"


def _ae(db, day, title, n=12):
    _seed(db, day, n=n, app_name=AE, kind="app", title=title)


def test_items_docs(tmp_path):
    db = str(tmp_path / "d.db")
    _ae(db, "2026-11-24", AEP + " *")
    _ae(db, "2026-11-24", AEP)
    _ae(db, "2026-11-24", "Adobe After Effects 2026 - /x/orbit-reels.aep")
    _ae(db, "2026-11-24", None)
    s = _day(db, "2026-11-24", {}, [])
    assert sorted(s["items"]) == [
        ("app", AE, "other", 60, False, AE),
        ("doc", "acme-portfolio.aep", "other", 120, False, AE),
        ("doc", "orbit-reels.aep", "other", 60, False, AE)]
    assert dict(s["apps"]) == {AE: 240}  # la TUI vede sempre l'app intera


def test_doc_override_only_that_file(tmp_path):
    db = str(tmp_path / "o.db")
    _ae(db, "2026-11-24", AEP)
    _ae(db, "2026-11-24", "Adobe After Effects 2026 - /x/orbit-reels.aep")
    ovs = [{"from": "2026-11-24", "to": "2026-11-24", "kind": "doc",
            "value": "ACME-portfolio.aep", "container": "acme"}]
    s = _day(db, "2026-11-24", {}, ovs)
    assert ("doc", "acme-portfolio.aep", "acme", 60, True, AE) in s["items"]
    assert ("doc", "orbit-reels.aep", "other", 60, False, AE) in s["items"]


def test_doc_rule_beats_app_rule(tmp_path):
    from cli import move_item, load_simple_yaml
    p = _c(tmp_path, "acme:\n  - {type: app, value: After Effects}\n")
    out = move_item(p, "doc", "orbit-reels.aep", "northwind")
    assert out == "moved orbit-reels.aep to 'northwind'"
    assert load_simple_yaml(p)["northwind"] == [{"type": "title_contains", "value": "orbit-reels.aep"}]
    db = str(tmp_path / "r.db")
    _ae(db, "2026-11-24", "Adobe After Effects 2026 - /x/orbit-reels.aep *")
    _ae(db, "2026-11-24", AEP)
    s = _day(db, "2026-11-24", load_simple_yaml(p), [])
    assert dict(s["containers"]) == {"northwind": 60, "acme": 60}


def test_move_period_doc(tmp_path):
    from cli import move_period
    from overrides import load_overrides
    p = _c(tmp_path)
    assert "moved" in move_period(p, "doc", "a.aep", "x", "2026-11-24", "2026-11-24")
    assert load_overrides(str(tmp_path / "overrides.yaml"))[0]["kind"] == "doc"


def test_stats_top_groups_docs_by_app(tmp_path, monkeypatch):
    import cli
    from test_stats import WED
    (tmp_path / "containers.yaml").write_text("")
    monkeypatch.setattr(cli, "BASE", str(tmp_path))
    db = str(tmp_path / "s.db")
    _ae(db, "2026-11-24", AEP)
    _ae(db, "2026-11-24", "Adobe After Effects 2026 - /x/orbit-reels.aep")
    top = cli.stats_json(db, "weekly", WED)["top"]
    assert top == [{"kind": "app", "value": AE, "secs": 120}]


def test_json_items_have_app(tmp_path, monkeypatch):
    import json
    import time
    import cli
    (tmp_path / "containers.yaml").write_text("")
    monkeypatch.setattr(cli, "BASE", str(tmp_path))
    db = str(tmp_path / "j.db")
    yday = time.strftime("%Y-%m-%d", time.localtime(time.time() - 86400))
    _ae(db, yday, AEP)
    d = json.loads(cli.run_cli(["daily", "--json", "--offset", "-1"], db=db))
    assert d["items"] == [{"kind": "doc", "value": "acme-portfolio.aep", "container": "other",
                           "secs": 60, "override": False, "app": AE}]


def test_always_other_beats_broader_rule(tmp_path):
    from cli import move_item, load_simple_yaml, summarize_range
    p = _c(tmp_path, "acme:\n  - {type: app, value: Figma}\n  - {type: path, value: lumen}\n")
    out = move_item(p, "doc", "Blue Fern", "other")
    assert "still in" not in out
    out = move_item(p, "path", "/w/lumen/old/", "other")
    assert "still in" not in out
    y = load_simple_yaml(p)
    assert y["acme"] == [{"type": "app", "value": "Figma"}, {"type": "path", "value": "lumen"}]
    assert y["other"] == [{"type": "title_contains", "value": "Blue Fern"},
                          {"type": "path", "value": "/w/lumen/old/"}]
    db = str(tmp_path / "f.db")
    _seed(db, "2026-11-24", app_name="Figma", kind="app", title="Blue Fern")
    _seed(db, "2026-11-24", app_name="Figma", kind="app", title="Lumen")
    s = _day(db, "2026-11-24", y, [])
    assert dict(s["containers"]) == {"acme": 60, "other": 60}
    # e si puo' riportarla in un progetto: la regola in other sparisce
    move_item(p, "doc", "Blue Fern", "acme")
    assert "other" not in load_simple_yaml(p) or load_simple_yaml(p)["other"] == [
        {"type": "path", "value": "/w/lumen/old/"}]
