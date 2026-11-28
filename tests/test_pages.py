"""Pagine Figma nel browser e regole `file` (file/pagina legati alla loro app o sito)."""
from match import apply_rules
from test_overrides import _c, _day, _seed

FIG = "figma.com"


def test_page_name():
    from match import page_name
    assert page_name(FIG, "Acme: Atlas – Figma", "Acme") == "Atlas"
    assert page_name(FIG, "Side Studio: deck – Fig…", "Side Studio") == "deck"
    assert page_name(FIG, "Acme: Blue Fern – Figm…", "Acme") == "Blue Fern"
    assert page_name("www.figma.com", "Atlas – Figma", None) == "Atlas"
    assert page_name(FIG, "Acme: Set up the remot…", "Acme") == "Set up the remot"
    assert page_name(FIG, "Audience · Deck X - Figma Slides", None) == "Audience · Deck X"
    assert page_name(FIG, "figma.com/slides/qWm?fuid=1", None) == ""
    assert page_name(FIG, "", "Acme") == "" and page_name(FIG, None, None) == ""
    assert page_name("youtube.com", "Video – YouTube", None) == ""


def _fig(db, day, title, profile="Acme", n=12):
    _seed(db, day, n=n, domain=FIG, title=title, profile=profile)


def test_items_pages(tmp_path):
    db = str(tmp_path / "p.db")
    _fig(db, "2026-11-24", "Acme: Atlas – Figma")
    _fig(db, "2026-11-24", "Acme: Atlas – Figm…")
    _fig(db, "2026-11-24", "Side Studio: deck – Fig…", profile="Side Studio")
    _fig(db, "2026-11-24", None)
    s = _day(db, "2026-11-24", {}, [])
    assert sorted(s["items"]) == [
        ("page", "Atlas", "other", 120, False, FIG),
        ("page", "deck", "other", 60, False, FIG),
        ("site", FIG, "other", 60, False, FIG)]
    assert dict(s["sites"]) == {FIG: 240}  # la TUI vede sempre il dominio intero


def test_page_override(tmp_path):
    db = str(tmp_path / "o.db")
    _fig(db, "2026-11-24", "Acme: Atlas – Figma")
    _fig(db, "2026-11-24", "Acme: deck – Figma")
    ovs = [{"from": "2026-11-24", "to": "2026-11-24", "kind": "page", "value": "atlas",
            "container": "x"}]
    s = _day(db, "2026-11-24", {}, ovs)
    assert ("page", "Atlas", "x", 60, True, FIG) in s["items"]
    assert ("page", "deck", "other", 60, False, FIG) in s["items"]


def test_file_rule_beats_longer_rules():
    prj = {"acme": [{"type": "domain", "value": "figma.com"},
                      {"type": "app", "value": "Adobe Photoshop 2027"}],
           "side": [{"type": "file", "value": "figma.com :: deck"}],
           "poster": [{"type": "file", "value": "Adobe Photoshop 2027 :: poster.psb"}]}
    fig = {"domain": FIG, "title": "Side Studio: deck – Fig…", "profile": "Side Studio"}
    assert apply_rules(fig, {}, prj)[0] == "side"
    ps = {"app_name": "Adobe Photoshop 2027", "title": "poster.psb @ 50% (RGB/8)"}
    assert apply_rules(ps, {}, prj)[0] == "poster"
    # stesso nome in un'altra app: la regola file non lo prende
    assert apply_rules({"app_name": "Keynote", "title": "deck"}, {}, prj)[0] == "other"
    # il profilo vince ancora su tutto
    prj["acme"].append({"type": "profile", "value": "Side Studio"})
    assert apply_rules(fig, {}, prj)[0] == "acme"


def test_move_always_page_writes_file_rule(tmp_path):
    from cli import move_item, load_simple_yaml, run_cli
    p = _c(tmp_path, "acme:\n  - {type: domain, value: figma.com}\n")
    assert move_item(p, "page", "deck", "side", scope=FIG) == "moved deck to 'side'"
    assert load_simple_yaml(p)["side"] == [{"type": "file", "value": "figma.com :: deck"}]
    move_item(p, "doc", "poster.psb", "poster", scope="Adobe Photoshop 2027")
    assert load_simple_yaml(p)["poster"] == [
        {"type": "file", "value": "Adobe Photoshop 2027 :: poster.psb"}]
    # senza scope (TUI/chat): resta title_contains
    move_item(p, "doc", "a.aep", "z")
    assert load_simple_yaml(p)["z"] == [{"type": "title_contains", "value": "a.aep"}]


def test_cli_move_in(tmp_path, monkeypatch):
    import cli
    from cli import load_simple_yaml, run_cli
    (tmp_path / "containers.yaml").write_text("")
    monkeypatch.setattr(cli, "BASE", str(tmp_path))
    assert "moved" in run_cli(["move", "page", "deck", "side", "--always", "--in", FIG])
    assert load_simple_yaml(str(tmp_path / "containers.yaml"))["side"] == [
        {"type": "file", "value": "figma.com :: deck"}]
    assert "moved" in run_cli(["move", "page", "Atlas", "x", "--from", "2026-11-24",
                               "--to", "2026-11-24", "--in", FIG])


def test_stats_top_groups_pages_by_site(tmp_path, monkeypatch):
    import cli
    from test_stats import WED
    (tmp_path / "containers.yaml").write_text("")
    monkeypatch.setattr(cli, "BASE", str(tmp_path))
    db = str(tmp_path / "s.db")
    _fig(db, "2026-11-24", "Acme: Atlas – Figma")
    _fig(db, "2026-11-24", "Acme: deck – Figma")
    assert cli.stats_json(db, "weekly", WED)["top"] == [{"kind": "site", "value": FIG, "secs": 120}]
