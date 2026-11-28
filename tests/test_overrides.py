"""Eccezioni 'solo questo periodo': file, matching, spostamenti."""
import os

O1 = {"from": "2026-11-24", "to": "2026-11-24", "kind": "site",
      "value": "x.com", "container": "personal"}
O2 = {"from": "2026-11-23", "to": "2026-11-29", "kind": "app",
      "value": "Slack", "container": "other"}


def test_roundtrip(tmp_path):
    from overrides import load_overrides, write_overrides
    p = str(tmp_path / "overrides.yaml")
    assert load_overrides(p) == []
    write_overrides(p, [O1, O2])
    assert load_overrides(p) == [O1, O2]


def test_override_for_fields():
    from overrides import override_for
    d = "2026-11-24"
    assert override_for({"domain": "X.com"}, d, [O1]) == "personal"
    app = dict(O1, kind="app", value="Dia")
    assert override_for({"app_name": "Dia", "domain": "a.com"}, d, [app]) == "personal"
    path = dict(O1, kind="path", value="/a/b/")
    assert override_for({"finder_path": "/a/b/c/"}, d, [path]) is None
    assert override_for({"finder_path": "/a/b/"}, d, [path]) == "personal"


def test_override_for_range_and_last_wins():
    from overrides import override_for
    week = dict(O1, **{"from": "2026-11-23", "to": "2026-11-29", "container": "a"})
    day = dict(O1, container="b")
    s = {"domain": "x.com"}
    assert override_for(s, "2026-11-24", [week, day]) == "b"
    assert override_for(s, "2026-11-25", [week, day]) == "a"
    assert override_for(s, "2026-11-30", [week, day]) is None
    assert override_for(s, None, [week, day]) is None


def test_overrides_path_is_sibling():
    from overrides import overrides_path_for
    assert overrides_path_for("/x/y/containers.yaml") == "/x/y/overrides.yaml"


def _ts(day, hour=12):
    import time
    y, m, d = map(int, day.split("-"))
    return int(time.mktime((y, m, d, hour, 0, 0, -1, -1, -1)))


def _seed(db, day, n=12, **fields):
    from collect import init_db, write_samples
    init_db(db)
    t = _ts(day)
    base = {"is_idle": 0, "app_name": "Dia", "kind": "browser", "success": "ok"}
    write_samples(db, [dict(base, ts=t + i * 5, **fields) for i in range(n)])


def _day(db, day, prj, ovs):
    from cli import summarize_range
    return summarize_range(db, _ts(day, 0), _ts(day, 0) + 86399, {}, prj, overrides=ovs)


def test_override_only_inside_range(tmp_path):
    db = str(tmp_path / "o.db")
    _seed(db, "2026-11-23", domain="x.com")
    _seed(db, "2026-11-24", domain="x.com")
    prj = {"work": [{"type": "domain", "value": "x.com"}]}
    ovs = [dict(O1)]  # x.com -> personal solo il 24
    today = _day(db, "2026-11-24", prj, ovs)
    assert ("personal", 60) in today["containers"]
    assert ("site", "x.com", "personal", 60, True, "x.com") in today["items"]
    yday = _day(db, "2026-11-23", prj, ovs)
    assert ("work", 60) in yday["containers"]
    assert ("site", "x.com", "work", 60, False, "x.com") in yday["items"]


def test_override_beats_profile(tmp_path):
    db = str(tmp_path / "p.db")
    _seed(db, "2026-11-24", domain="x.com", profile="Work")
    prj = {"work": [{"type": "profile", "value": "Work"}]}
    ovs = [dict(O1, kind="app", value="Dia", container="other")]
    s = _day(db, "2026-11-24", prj, ovs)
    assert ("other", 60) in s["containers"] and ("work", 0) in s["containers"]


def test_items_partition(tmp_path):
    db = str(tmp_path / "i.db")
    _seed(db, "2026-11-24", domain="x.com")
    _seed(db, "2026-11-24", app_name="Finder", kind="finder", finder_path="/a/b/")
    _seed(db, "2026-11-24", app_name="Figma", kind="app")
    s = _day(db, "2026-11-24", {}, [])
    assert sorted(s["items"]) == [("app", "Figma", "other", 60, False, "Figma"),
                                  ("path", "/a/b/", "other", 60, False, ""),
                                  ("site", "x.com", "other", 60, False, "x.com")]


def _c(tmp_path, text=""):
    p = str(tmp_path / "containers.yaml")
    with open(p, "w") as f:
        f.write(text)
    return p


def test_move_period_appends(tmp_path):
    from cli import move_period
    from overrides import load_overrides
    p = _c(tmp_path)
    out = move_period(p, "site", "x.com", "personal", "2026-11-24", "2026-11-24")
    assert out == "moved x.com to 'personal' for 2026-11-24"
    assert load_overrides(str(tmp_path / "overrides.yaml")) == [O1]
    out = move_period(p, "app", "Slack", "other", "2026-11-23", "2026-11-29")
    assert out.endswith("for 2026-11-23..2026-11-29")
    assert load_overrides(str(tmp_path / "overrides.yaml")) == [O1, O2]
    assert os.listdir(str(tmp_path / "hist"))
    assert "unsupported" in move_period(p, "site", "a,b", "x", "2026-11-24", "2026-11-24")
    assert "kind" in move_period(p, "title", "a", "x", "2026-11-24", "2026-11-24")


def test_move_period_expands_home(tmp_path):
    from cli import move_period
    from overrides import load_overrides
    p = _c(tmp_path)
    move_period(p, "path", "~/Downloads/x/", "dl", "2026-11-24", "2026-11-24")
    assert load_overrides(str(tmp_path / "overrides.yaml"))[0]["value"] == \
        os.path.expanduser("~/Downloads/x/")


def test_move_item_clears_overrides(tmp_path):
    from cli import move_item, load_simple_yaml
    from overrides import load_overrides, write_overrides
    p = _c(tmp_path)
    o = str(tmp_path / "overrides.yaml")
    write_overrides(o, [O1, O2])
    move_item(p, "site", "X.com", "b")
    assert load_overrides(o) == [O2]
    assert load_simple_yaml(p)["b"] == [{"type": "domain", "value": "X.com"}]


def test_move_item_other_removes_rule(tmp_path):
    from cli import move_item, load_simple_yaml
    p = _c(tmp_path, "a:\n  - {type: domain, value: x.com}\n  - {type: app, value: Figma}\n")
    out = move_item(p, "site", "x.com", "other")
    assert "always goes to general" in out
    assert load_simple_yaml(p)["a"] == [{"type": "app", "value": "Figma"}]
    assert load_simple_yaml(p)["other"] == [{"type": "domain", "value": "x.com"}]


def test_undo_restores_pair(tmp_path):
    from cli import containers_undo, move_period, move_item
    from overrides import load_overrides
    p = _c(tmp_path, "a:\n  - {type: domain, value: x.com}\n")
    o = str(tmp_path / "overrides.yaml")
    move_period(p, "site", "x.com", "personal", "2026-11-24", "2026-11-24")
    before = open(p).read()
    move_item(p, "site", "x.com", "b")  # cambia entrambi i file
    assert load_overrides(o) == []
    containers_undo(p)
    assert open(p).read() == before and load_overrides(o) == [O1]


def test_undo_without_overrides_backup(tmp_path):
    from cli import containers_undo, history_dir
    from overrides import write_overrides, load_overrides
    p = _c(tmp_path, "now:\n")
    os.makedirs(history_dir())
    with open(os.path.join(history_dir(), "containers-20260101-000000.yaml"), "w") as f:
        f.write("old:\n")
    write_overrides(str(tmp_path / "overrides.yaml"), [O1])
    assert "restored" in containers_undo(p)
    assert open(p).read() == "old:\n"
    assert load_overrides(str(tmp_path / "overrides.yaml")) == [O1]


def test_undo_twice_walks_back(tmp_path, monkeypatch):
    import cli
    from cli import containers_undo, move_period
    from overrides import load_overrides
    # backup con lo stesso secondo: il nome deve restare unico
    p = _c(tmp_path, "a:\n")
    o = str(tmp_path / "overrides.yaml")
    move_period(p, "site", "x.com", "personal", "2026-11-24", "2026-11-24")
    move_period(p, "app", "Slack", "other", "2026-11-23", "2026-11-29")
    assert "restored" in containers_undo(p)
    assert load_overrides(o) == [O1]
    assert "restored" in containers_undo(p)
    assert load_overrides(o) == []
    assert containers_undo(p) == "nothing to undo"


def test_ignored_excluded_from_totals(tmp_path):
    db = str(tmp_path / "ig.db")
    for d in ("2026-11-23", "2026-11-24"):
        _seed(db, d, domain="x.com")
        _seed(db, d, domain="y.com")
    ovs = [dict(O1, container="ignored")]  # x.com ignorato solo il 24
    s = _day(db, "2026-11-24", {}, ovs)
    assert s["total"] == 60 and s["n"] == 12
    assert ("ignored", 60) in s["containers"]
    assert dict(s["sites"]) == {"y.com": 60}
    assert ("site", "x.com", "ignored", 60, True, "x.com") in s["items"]
    assert _day(db, "2026-11-23", {}, ovs)["total"] == 120


def test_footer_total_excludes_ignored(tmp_path, monkeypatch):
    import time
    import cli
    from overrides import write_overrides
    monkeypatch.setattr(cli, "BASE", str(tmp_path))
    db = str(tmp_path / "f.db")
    today = time.strftime("%Y-%m-%d", time.localtime(time.time() - 86400))  # ieri: tutto il giorno
    _seed(db, today, domain="x.com")
    _seed(db, today, domain="y.com")
    write_overrides(str(tmp_path / "overrides.yaml"), [dict(O1, **{"from": today, "to": today,
                                                              "container": "ignored"})])
    _label, total, _n = cli.period_total(db, "daily", time.time(), -1)
    assert total == "1m"
