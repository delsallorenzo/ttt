"""Matching context/project in lettura. Solo stdlib."""
import re


def doc_name(app, title):
    """Il file dentro un'app, dal titolo finestra; '' se il titolo non ne indica uno."""
    t = re.sub(r"\s+@\s.*$", "", (title or "").strip())  # zoom di Photoshop/Illustrator
    t = re.sub(r"\s*[*•]$", "", t)  # modifiche non salvate
    a = (app or "").lower()
    parts = [p.strip() for p in re.split(r"\s[-—–]\s", t) if p.strip()]
    parts = [p for p in parts if not (a and (a in p.lower() or p.lower() in a))]  # nome app (con/senza versione)
    if not parts:
        return ""
    return parts[0].rstrip("/").rsplit("/", 1)[-1] if "/" in parts[0] else parts[0]


PAGE_SITES = ("figma.com",)  # siti divisi per pagina (dal titolo finestra)


def page_name(domain, title, profile=None):
    """Il file Figma aperto nel browser, dal titolo finestra di Dia; '' se non c'e'."""
    if not any(s in (domain or "").lower() for s in PAGE_SITES):
        return ""
    t = (title or "").strip()
    if profile and t.startswith(profile + ": "):
        t = t[len(profile) + 2:]  # Dia antepone il profilo
    t = re.sub(r"…$", "", t)  # Dia accorcia i titoli lunghi
    t = re.sub(r"\s+[–—-]\s*(Figma( Slides| Jam)?|Figm|Fig|Fi|F)?$", "", t).strip()
    return "" if "/" in t.split(" ")[0] else t  # un URL al posto del titolo: niente pagina


def _hits(rules, sample):
    domain = (sample.get("domain") or "").lower()
    path = (sample.get("finder_path") or "").lower()
    app = (sample.get("app_name") or "").lower()
    title = (sample.get("title") or "").lower()
    profile = (sample.get("profile") or "").lower()
    day = sample.get("day")
    out = []
    for name, rs in (rules or {}).items():
        arch = next((r.get("value") for r in rs if r.get("type") == "archived"), None)
        if arch and day and day >= arch:
            continue  # container archiviato: le sue regole valgono solo prima di quel giorno
        for r in rs:
            v = (r.get("value") or "").lower()
            if not v:
                continue
            t = r.get("type")
            if t == "domain" and v in domain:
                out.append((name, v))
            elif t == "path" and v in path:
                out.append((name, v))
            elif t == "app" and v in app:
                out.append((name, v))
            elif t == "title_contains" and v in title:
                out.append((name, v))
            elif t == "profile" and v == profile:
                out.append((name, v, 2))
            elif t == "file" and _file_hit(v, sample):
                out.append((name, v, 1))
    return [h if len(h) == 3 else h + (0,) for h in out]


def _file_hit(v, sample):
    """Regola file 'scope :: nome': quel file/pagina dentro quell'app o sito."""
    scope, _, name = v.partition(" :: ")
    if not name:
        return False
    if scope in (sample.get("domain") or "").lower():
        got = page_name(sample.get("domain"), sample.get("title"), sample.get("profile"))
    elif scope in (sample.get("app_name") or "").lower():
        got = doc_name(sample.get("app_name"), sample.get("title"))
    else:
        return False
    return got.lower() == name


def _pick(hits):
    # Profilo Dia > regola file > regola piu' lunga; a parita' la prima nel file.
    best = None
    for name, v, prio in hits:
        if best is None or (prio, len(v)) > best[1]:
            best = (name, (prio, len(v)))
    return best[0] if best else None


def apply_rules(sample, contexts, projects):
    """Returns (project, context). Priority: project > context > other."""
    project = _pick(_hits(projects, sample)) or "other"
    context = _pick(_hits(contexts, sample)) or "other"
    return project, context
