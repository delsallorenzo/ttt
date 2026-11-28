"""Raggruppamenti di container: un container messo dentro un altro (regola `group`)."""
import json

from test_overrides import _c

Y = "acme:\n  - {type: domain, value: acme.com}\nbeta:\n  - {type: domain, value: beta.com}\n" \
    "gamma:\n  - {type: domain, value: gamma.com}\n"


def _groups(p):
    from cli import container_groups, load_simple_yaml
    return container_groups(load_simple_yaml(p))


def test_group_and_ungroup(tmp_path):
    from cli import containers_cmd, load_simple_yaml
    p = _c(tmp_path, Y)
    assert containers_cmd(["group", "beta", "acme"], p) == "beta is now grouped under acme"
    assert _groups(p) == {"beta": "acme"}
    assert load_simple_yaml(p)["beta"][-1] == {"type": "group", "value": "acme"}
    # un solo livello: gamma dentro beta finisce sotto acme
    containers_cmd(["group", "gamma", "beta"], p)
    assert _groups(p) == {"beta": "acme", "gamma": "acme"}
    # spostare un capogruppo dentro un altro porta con se' i suoi
    containers_cmd(["ungroup", "beta"], p)
    containers_cmd(["ungroup", "gamma"], p)
    containers_cmd(["group", "beta", "acme"], p)
    assert containers_cmd(["group", "acme", "gamma"], p) == "acme is now grouped under gamma"
    assert _groups(p) == {"acme": "gamma", "beta": "gamma"}
    assert containers_cmd(["ungroup", "beta"], p) == "beta is no longer grouped"
    assert _groups(p) == {"acme": "gamma"}


def test_group_rejects(tmp_path):
    from cli import containers_cmd
    p = _c(tmp_path, Y)
    for args in (["group", "beta", "beta"], ["group", "other", "acme"], ["group", "beta", "ignored"],
                 ["group", "nope", "acme"], ["group", "beta"]):
        assert containers_cmd(args, p).startswith(("can't", "no container", "usage"))
    assert _groups(p) == {}


def test_group_rule_does_not_match_samples(tmp_path):
    from cli import containers_cmd, load_simple_yaml
    from match import apply_rules
    p = _c(tmp_path, Y)
    containers_cmd(["group", "beta", "acme"], p)
    prj = load_simple_yaml(p)
    assert apply_rules({"domain": "beta.com"}, {}, prj)[0] == "beta"
    assert apply_rules({"title": "acme"}, {}, prj)[0] == "other"


def test_rm_and_rename_keep_groups_consistent(tmp_path):
    from cli import chat_exec, containers_cmd
    p = _c(tmp_path, Y)
    containers_cmd(["group", "beta", "acme"], p)
    chat_exec({"tool": "rename_container", "old": "acme", "new": "acme2"},
              {"db": "", "containers": p})
    assert _groups(p) == {"beta": "acme2"}
    containers_cmd(["rm", "acme2"], p)
    assert _groups(p) == {}


def test_json_has_group(tmp_path, monkeypatch):
    import cli
    from test_cli import seed
    (tmp_path / "containers.yaml").write_text(Y)
    monkeypatch.setattr(cli, "BASE", str(tmp_path))
    cli.containers_cmd(["group", "beta", "acme"])
    db = str(tmp_path / "g.db")
    seed(db, active_samples=1)
    d = json.loads(cli.run_cli(["daily", "--json"], db=db))
    assert {c["name"]: c["group"] for c in d["containers"]} == {
        "acme": "", "beta": "acme", "gamma": "", "other": "", "ignored": ""}
