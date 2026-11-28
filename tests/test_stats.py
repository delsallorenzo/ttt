"""Statistiche e heatmap: calcolate in Python, la finestra le disegna."""
import time

from test_overrides import _seed, _ts

WED = _ts("2026-11-25", 15)


def _base(tmp_path, monkeypatch, text="work:\n  - {type: domain, value: github.com}\n"):
    import cli
    (tmp_path / "containers.yaml").write_text(text)
    monkeypatch.setattr(cli, "BASE", str(tmp_path))
    return str(tmp_path / "s.db")


def test_bucket_totals_day_and_hour(tmp_path):
    from cli import bucket_totals
    from collect import init_db, write_samples
    db = str(tmp_path / "b.db")
    init_db(db)
    base = {"is_idle": 0, "app_name": "Figma", "kind": "app", "success": "ok"}
    write_samples(db, [dict(base, ts=_ts("2026-11-24", h) + i * 5) for h in (10, 15) for i in range(12)])
    frm, to = _ts("2026-11-24", 0), _ts("2026-11-24", 0) + 86399
    assert bucket_totals(db, frm, to, {}, [], "day") == {"2026-11-24": {"other": 120}}
    assert bucket_totals(db, frm, to, {}, [], "hour") == {"10": {"other": 60}, "15": {"other": 60}}


def test_stats_week_bars_and_avg(tmp_path, monkeypatch):
    from cli import stats_json
    db = _base(tmp_path, monkeypatch)
    _seed(db, "2026-11-23", n=720, domain="github.com")  # lunedi': 1h work
    _seed(db, "2026-11-24", n=120, domain="x.com")       # martedi': 10m other
    s = stats_json(db, "weekly", WED)
    assert len(s["bars"]) == 7
    assert s["bars"][0] == {"label": "Mon 23", "assigned": 3600, "other": 0}
    assert s["bars"][1] == {"label": "Tue 24", "assigned": 0, "other": 600}
    assert s["total"] == 4200 and s["active_days"] == 1 and s["avg_active_day"] == 3600
    assert s["by_container"] == [{"name": "work", "secs": 3600}, {"name": "other", "secs": 600}]
    assert [d["day"] for d in s["by_weekday"]] == ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    assert s["by_weekday"][0]["avg"] == 3600 and s["by_weekday"][1]["avg"] == 0
    assert s["top"][0] == {"kind": "site", "value": "github.com", "secs": 3600}


def test_stats_day_bars_are_hours(tmp_path, monkeypatch):
    from cli import stats_json
    db = _base(tmp_path, monkeypatch)
    _seed(db, "2026-11-24", domain="x.com")
    s = stats_json(db, "daily", WED, -1)
    assert [b["label"] for b in s["bars"]][:2] == ["00", "01"] and len(s["bars"]) == 24
    assert s["bars"][12] == {"label": "12", "assigned": 0, "other": 60}


def test_stats_excludes_ignored(tmp_path, monkeypatch):
    from cli import stats_json
    from overrides import write_overrides
    db = _base(tmp_path, monkeypatch)
    _seed(db, "2026-11-24", domain="x.com")
    _seed(db, "2026-11-24", domain="y.com")
    write_overrides(str(tmp_path / "overrides.yaml"), [
        {"from": "2026-11-24", "to": "2026-11-24", "kind": "site", "value": "x.com",
         "container": "ignored"}])
    s = stats_json(db, "weekly", WED)
    assert s["total"] == 60
    assert s["by_container"] == [{"name": "other", "secs": 60}]
    assert [t["value"] for t in s["top"]] == ["y.com"]


def test_heatmap_last_year(tmp_path, monkeypatch):
    from cli import heatmap_json
    db = _base(tmp_path, monkeypatch)
    now = time.time()
    yday = time.strftime("%Y-%m-%d", time.localtime(now - 86400))
    old = time.strftime("%Y-%m-%d", time.localtime(now - 400 * 86400))
    _seed(db, yday, domain="x.com")
    _seed(db, old, domain="x.com")
    assert heatmap_json(db, now) == {"days": [{"date": yday, "secs": 60}]}
