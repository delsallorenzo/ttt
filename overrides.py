"""Eccezioni 'solo questo periodo': voce -> container fra due date. Solo stdlib."""
import os

from match import doc_name, page_name

KEYS = ("from", "to", "kind", "value", "container")
ITEM_FIELD = {"site": "domain", "app": "app_name", "path": "finder_path", "doc": "title",
              "page": "title"}


def overrides_path_for(cpath):
    return os.path.join(os.path.dirname(cpath), "overrides.yaml")


def load_overrides(path):
    from cli import load_simple_yaml  # import tardivo: cli importa questo modulo
    return [{k: o.get(k, "") for k in KEYS}
            for o in load_simple_yaml(path).get("overrides", [])]


def write_overrides(path, items):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        f.write("overrides:\n")
        for o in items:
            f.write("  - {" + ", ".join(f"{k}: {o[k]}" for k in KEYS) + "}\n")
    os.replace(tmp, path)  # scrittura atomica


def override_for(sample, day, overrides):
    """Container dell'ultima eccezione che combacia (valore esatto, giorno nell'intervallo)."""
    if not day:
        return None
    hit = None
    for o in overrides or ():
        if o["kind"] == "doc":
            v = doc_name(sample.get("app_name"), sample.get("title")).lower()
        elif o["kind"] == "page":
            v = page_name(sample.get("domain"), sample.get("title"), sample.get("profile")).lower()
        else:
            field = ITEM_FIELD.get(o["kind"])
            v = (sample.get(field) or "").lower() if field else ""
        if v and v == o["value"].lower() and o["from"] <= day <= o["to"]:
            hit = o["container"]
    return hit
