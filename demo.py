"""Dati finti per screenshot e prove: `python3 demo.py DIR` crea DIR/home/.usage/usage.db
(un anno, 8 progetti) e DIR/containers.yaml. Poi: HOME=DIR/home con il codice copiato in DIR."""
import os
import random
import sys
import time

from collect import init_db, write_samples

CONTAINERS = """acme:
  - {type: domain, value: acme.com}
  - {type: file, value: figma.com :: Acme Website}
  - {type: file, value: After Effects :: acme-launch.aep}
  - {type: path, value: /Work/acme/}
  - {type: file, value: Zed :: site.css}
nova:
  - {type: domain, value: nova.io}
  - {type: file, value: figma.com :: Nova App}
  - {type: file, value: Zed :: app.tsx}
lumen:
  - {type: file, value: figma.com :: Lumen Brand}
  - {type: path, value: /Work/lumen/}
  - {type: file, value: Adobe Photoshop 2027 :: lumen-poster.psd}
orbit:
  - {type: file, value: After Effects :: orbit-reel.aep}
  - {type: domain, value: orbit.studio}
fern:
  - {type: file, value: Adobe Illustrator 2027 :: fern-logo.ai}
  - {type: domain, value: bluefern.co}
atlas:
  - {type: file, value: figma.com :: Atlas Deck}
  - {type: domain, value: linear.app}
studio:
  - {type: app, value: Terminal}
  - {type: domain, value: github.com}
  - {type: path, value: /Desktop/}
admin:
  - {type: domain, value: mail.google.com}
  - {type: app, value: Numbers}
  - {type: group, value: studio}
"""

H = "/Users/demo"  # cartella home dei percorsi finti: main() la sostituisce con DIR/home


def work():
    """(peso, campione): cosa si fa in un'ora di lavoro tipica."""
    return [
    (9, {"kind": "browser", "app_name": "Dia", "domain": "figma.com", "title": "Acme Website – Figma"}),
    (6, {"kind": "browser", "app_name": "Dia", "domain": "figma.com", "title": "Nova App – Figma"}),
    (5, {"kind": "browser", "app_name": "Dia", "domain": "figma.com", "title": "Lumen Brand – Figma"}),
    (3, {"kind": "browser", "app_name": "Dia", "domain": "figma.com", "title": "Atlas Deck – Figma"}),
    (7, {"kind": "app", "app_name": "After Effects", "title": "Adobe After Effects 2026 - /Work/orbit/orbit-reel.aep"}),
    (4, {"kind": "app", "app_name": "After Effects", "title": "Adobe After Effects 2026 - /Work/acme/acme-launch.aep"}),
    (4, {"kind": "app", "app_name": "Adobe Photoshop 2027", "title": "lumen-poster.psd @ 50% (RGB/8)"}),
    (3, {"kind": "app", "app_name": "Adobe Illustrator 2027", "title": "fern-logo.ai @ 66% (RGB/Preview)"}),
    (5, {"kind": "app", "app_name": "Terminal", "title": "studio — zsh"}),
    (4, {"kind": "browser", "app_name": "Dia", "domain": "github.com", "title": "Pull requests"}),
    (3, {"kind": "browser", "app_name": "Dia", "domain": "linear.app", "title": "Atlas — Linear"}),
    (2, {"kind": "browser", "app_name": "Dia", "domain": "acme.com", "title": "Acme"}),
    (2, {"kind": "browser", "app_name": "Dia", "domain": "nova.io", "title": "Nova"}),
    (2, {"kind": "browser", "app_name": "Dia", "domain": "bluefern.co", "title": "Fern"}),
    (3, {"kind": "browser", "app_name": "Dia", "domain": "mail.google.com", "title": "Inbox"}),
    (1, {"kind": "app", "app_name": "Numbers", "title": "invoices-2026.numbers"}),
    (2, {"kind": "browser", "app_name": "Dia", "domain": "app.slack.com", "title": "Slack"}),
    (2, {"kind": "browser", "app_name": "Dia", "domain": "youtube.com", "title": "YouTube"}),
    (1, {"kind": "browser", "app_name": "Dia", "domain": "news.ycombinator.com", "title": "Hacker News"}),
    (2, {"kind": "finder", "app_name": "Finder", "finder_path": f"{H}/Work/orbit/renders/"}),
    (2, {"kind": "finder", "app_name": "Finder", "finder_path": f"{H}/Downloads/"}),
    (1, {"kind": "finder", "app_name": "Finder", "finder_path": f"{H}/Work/acme/exports/"}),
    (1, {"kind": "finder", "app_name": "Finder", "finder_path": f"{H}/Work/lumen/assets/"}),
    (1, {"kind": "finder", "app_name": "Finder", "finder_path": f"{H}/Work/fern/logo/"}),
    (1, {"kind": "finder", "app_name": "Finder", "finder_path": f"{H}/Desktop/"}),
    (1, {"kind": "finder", "app_name": "Finder", "finder_path": f"{H}/Work/orbit/footage/"}),
    (1, {"kind": "finder", "app_name": "Finder", "finder_path": f"{H}/Work/nova/specs/"}),
    (1, {"kind": "finder", "app_name": "Finder", "finder_path": f"{H}/Work/atlas/deck/"}),
    (1, {"kind": "finder", "app_name": "Finder", "finder_path": f"{H}/Documents/invoices/"}),
    (2, {"kind": "app", "app_name": "Zed", "title": "site.css — acme-web"}),
    (1, {"kind": "app", "app_name": "Zed", "title": "app.tsx — nova"}),
    (1, {"kind": "app", "app_name": "Notes", "title": "Ideas"}),
    ]


def main(out):
    global H
    H = os.path.join(os.path.abspath(out), "home")  # in finestra: ~/Work/...
    WORK = work()
    random.seed(7)
    os.makedirs(os.path.join(out, "home", ".usage"), exist_ok=True)
    with open(os.path.join(out, "containers.yaml"), "w") as f:
        f.write(CONTAINERS)
    db = os.path.join(out, "home", ".usage", "usage.db")
    if os.path.exists(db):
        os.remove(db)
    init_db(db)
    now = time.time()
    today = time.mktime(time.localtime(now)[:3] + (0, 0, 0, 0, 0, -1))
    weights = [w for w, _ in WORK]
    rows = []
    for back in range(364, -1, -1):
        day = today - back * 86400
        wd = time.localtime(day).tm_wday
        hours = random.uniform(1, 3) if wd >= 5 else random.uniform(5.5, 9.5)
        if random.random() < 0.08:
            continue  # qualche giorno libero
        t = day + 9 * 3600 + random.randint(0, 3600)
        end = min(t + hours * 3600, now)
        while t < end:
            block = random.randint(4, 30) * 60  # un blocco di lavoro su una cosa
            s = random.choices(WORK, weights)[0][1]
            for ts in range(int(t), int(min(t + block, end)), 5):
                rows.append(dict(s, ts=ts, is_idle=0, success="ok"))
            t += block + random.choice([0, 0, 0, 300, 900])
    write_samples(db, rows)
    print(f"{len(rows)} samples in {db}")


if __name__ == "__main__":
    main(sys.argv[1])
