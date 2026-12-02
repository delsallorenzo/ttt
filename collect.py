"""Sampler: un campione grezzo dell'app in primo piano. Solo stdlib."""
import os
import re
import sqlite3
from urllib.parse import urlparse

SCHEMA_PATH = os.path.join(os.path.dirname(__file__), "schema.sql")
IDLE_SECS = int(os.environ.get("USAGE_IDLE_SECS", "120"))
WEIGHT_SECS = 5

BROWSER_URL_SCRIPT = {
    "Dia": 'tell application "Dia" to get URL of active tab of front window',
    "Google Chrome": 'tell application "Google Chrome" to get URL of active tab of front window',
    "Chromium": 'tell application "Chromium" to get URL of active tab of front window',
    "Arc": 'tell application "Arc" to get URL of active tab of front window',
    "Brave Browser": 'tell application "Brave Browser" to get URL of active tab of front window',
    "Safari": 'tell application "Safari" to get URL of front document',
}

TITLE_SCRIPT = (
    'tell application "System Events" to get title of first window '
    "of (first process whose frontmost is true)"
)
DIA_PROFILE_SCRIPT = 'tell application "Dia" to get name of active profile of front window'
FINDER_SCRIPT = (
    'tell application "Finder" to get POSIX path of '
    "(target of front Finder window as alias)"
)


def _run(args, timeout=8):
    import subprocess

    r = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout or "osascript error").strip()[:160])
    return (r.stdout or "").strip()


def normalize_domain(url):
    """Solo host, minuscolo, senza www. Senza host -> 'private', vuoto -> None."""
    if not url:
        return None
    host = urlparse(url.strip()).hostname
    if not host:
        return "private"
    host = host.lower()
    if host.startswith("www."):
        host = host[4:]
    return host


def _front_asn():
    import subprocess

    r = subprocess.run(["lsappinfo", "front"], capture_output=True, text=True, timeout=5)
    return (r.stdout or "").strip().split()[0]


def _app_info(asn):
    import subprocess

    name, bundle = None, None
    try:
        out = subprocess.run(["lsappinfo", "info", "-only", "name", "-asn", asn],
                             capture_output=True, text=True, timeout=5).stdout
        m = re.search(r'"([^"]+)"', out)
        name = m.group(1) if m else None
    except Exception:
        pass
    try:
        out = subprocess.run(["lsappinfo", "info", "-only", "bundleid", "-asn", asn],
                             capture_output=True, text=True, timeout=5).stdout
        m = re.search(r'bundleID="([^"]+)"', out)
        bundle = m.group(1) if m else None
    except Exception:
        pass
    return name, bundle


def _idle_seconds():
    import subprocess

    out = subprocess.run(["ioreg", "-c", "IOHIDSystem"],
                         capture_output=True, text=True, timeout=5).stdout
    m = re.search(r'"HIDIdleTime"\s*=\s*(\d+)', out or "")
    return int(m.group(1)) / 1e9 if m else 0.0


def _fourcc(s):
    import struct
    return struct.unpack(">I", s.encode())[0]


def av_busy():
    """Un processo registra dal microfono o una webcam e' accesa (call, video)?
    CoreAudio/CoreMediaIO via ctypes: nessun permesso, nessuna dipendenza. Errori -> False."""
    import ctypes

    class Addr(ctypes.Structure):
        _fields_ = [("sel", ctypes.c_uint32), ("scope", ctypes.c_uint32), ("elem", ctypes.c_uint32)]

    u32, ptr = ctypes.c_uint32, ctypes.c_void_p
    try:
        ca = ctypes.CDLL("/System/Library/Frameworks/CoreAudio.framework/CoreAudio")
        cm = ctypes.CDLL("/System/Library/Frameworks/CoreMediaIO.framework/CoreMediaIO")
        ca.AudioObjectGetPropertyDataSize.argtypes = [u32, ptr, u32, ptr, ctypes.POINTER(u32)]
        ca.AudioObjectGetPropertyData.argtypes = [u32, ptr, u32, ptr, ctypes.POINTER(u32), ptr]
        cm.CMIOObjectGetPropertyDataSize.argtypes = [u32, ptr, u32, ptr, ctypes.POINTER(u32)]
        # CMIO ha un argomento in piu' (dataSize in ingresso)
        cm.CMIOObjectGetPropertyData.argtypes = [u32, ptr, u32, ptr, u32, ctypes.POINTER(u32), ptr]
        glob = _fourcc("glob")

        def objects(size_fn, get, sel):
            a, n = Addr(_fourcc(sel), glob, 0), u32(0)
            if size_fn(1, ctypes.byref(a), 0, None, ctypes.byref(n)) or not n.value:
                return []
            buf = (u32 * (n.value // 4))()
            return list(buf) if get(a, n, buf) == 0 else []

        def flag(get, obj, sel):
            v = u32(0)
            return get(obj, Addr(_fourcc(sel), glob, 0), v) == 0 and v.value != 0

        def ca_get(obj, a, v):
            return ca.AudioObjectGetPropertyData(obj, ctypes.byref(a), 0, None, ctypes.byref(u32(4)),
                                                 ctypes.byref(v))

        def cm_get(obj, a, v):
            return cm.CMIOObjectGetPropertyData(obj, ctypes.byref(a), 0, None, 4, ctypes.byref(u32(0)),
                                                ctypes.byref(v))

        procs = objects(ca.AudioObjectGetPropertyDataSize,
                        lambda a, n, buf: ca.AudioObjectGetPropertyData(1, ctypes.byref(a), 0, None,
                                                                        ctypes.byref(n), buf), "prs#")
        if any(flag(ca_get, p, "piri") for p in procs):  # processo che registra dall'ingresso
            return True
        cams = objects(cm.CMIOObjectGetPropertyDataSize,
                       lambda a, n, buf: cm.CMIOObjectGetPropertyData(1, ctypes.byref(a), 0, None, n.value,
                                                                      ctypes.byref(u32(0)), buf), "dev#")
        return any(flag(cm_get, d, "gone") for d in cams)  # webcam in uso da qualcuno
    except Exception:
        return False


AE_PREFS_GLOB = "~/Library/Preferences/Adobe/After Effects/*/Adobe After Effects * Prefs.txt"
_ae_cache = {}


def parse_ae_mru(text):
    """Ultimo progetto aperto dal file prefs di AE ('' se assente). Righe lunghe spezzate con `"\\`."""
    m = re.search(r'"MRU Project Path ID # 0, File Path" = "((?:[^"]*"\\\s*")*[^"]*)"', text)
    return re.sub(r'"\\\s*"', "", m.group(1)) if m else ""


def ae_project():
    """AE 2027 non espone finestre via Accessibility: il progetto corrente e' il primo MRU.
    AE tiene aperto un solo progetto alla volta, quindi l'MRU #0 e' quello corrente."""
    import glob

    files = glob.glob(os.path.expanduser(AE_PREFS_GLOB))
    if not files:
        return ""
    path = max(files, key=os.path.getmtime)
    mtime = os.path.getmtime(path)
    if _ae_cache.get("key") != (path, mtime):
        with open(path, encoding="utf-8", errors="replace") as f:
            _ae_cache.update(key=(path, mtime), value=parse_ae_mru(f.read().replace("\r", "\n")))
    return _ae_cache["value"]


def collect_sample(now_epoch, idle_limit=IDLE_SECS, allow_browser=True):
    sample = {"ts": now_epoch, "app_name": None, "bundle_id": None,
              "kind": "app", "domain": None, "finder_path": None,
              "title": None, "is_idle": 0, "success": "ok", "error_code": None,
              "profile": None}
    try:
        name, bundle = _app_info(_front_asn())
    except Exception as e:
        sample.update(success="denied_or_error", error_code=str(e)[:160])
        return sample
    sample["app_name"], sample["bundle_id"] = name, bundle
    try:
        # fermo da troppo, ma in call (microfono/webcam accesi) non e' una pausa
        idle = _idle_seconds() > idle_limit and not av_busy()
    except Exception:
        idle = False
    if (name or "") in ("loginwindow", "ScreenSaverEngine"):
        idle = True
    sample["is_idle"] = 1 if idle else 0

    if name in BROWSER_URL_SCRIPT:
        sample["kind"] = "browser"
        if not allow_browser:
            sample.update(success="backoff", domain=None)
        else:
            try:
                url = _run(["osascript", "-e", BROWSER_URL_SCRIPT[name]])
                sample["domain"] = normalize_domain(url) if url else "private"
                if not url:
                    sample["success"] = "no_tab"
            except Exception as e:
                sample.update(success="denied_or_error",
                              error_code=str(e)[:160], domain=None)
            if name == "Dia" and sample["success"] != "denied_or_error":
                try:
                    sample["profile"] = _run(["osascript", "-e", DIA_PROFILE_SCRIPT]) or None
                except Exception:
                    pass  # shortcut: profilo best-effort, il campione resta valido
    elif name == "Finder":
        sample["kind"] = "finder"
        try:
            sample["finder_path"] = _run(["osascript", "-e", FINDER_SCRIPT])
        except Exception as e:
            sample.update(success="denied_or_error", error_code=str(e)[:160])
    try:
        sample["title"] = _run(["osascript", "-e", TITLE_SCRIPT]) or None
    except Exception:
        sample["title"] = None  # shortcut: titolo best-effort, mai bloccare il campione
    if name == "After Effects" and (sample["title"] or "After Effects") == "After Effects":
        try:
            sample["title"] = ae_project() or sample["title"]
        except Exception:
            pass
    return sample


def init_db(path):
    path = os.path.expanduser(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(SCHEMA_PATH) as f:
        sql = f.read()
    con = sqlite3.connect(path)
    try:
        con.executescript(sql)
        cols = {r[1] for r in con.execute("PRAGMA table_info(samples)")}
        if "profile" not in cols:  # DB creati prima del profilo Dia: aggiungi, dati intatti
            con.execute("ALTER TABLE samples ADD COLUMN profile TEXT")
            con.commit()
    finally:
        con.close()


def write_samples(db, rows):
    con = sqlite3.connect(os.path.expanduser(db))
    try:
        con.executemany(
            "INSERT INTO samples(ts,app_name,bundle_id,kind,domain,finder_path,"
            "title,is_idle,success,error_code,profile) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            [(r.get("ts"), r.get("app_name"), r.get("bundle_id"),
              r.get("kind", "app"), r.get("domain"), r.get("finder_path"),
              r.get("title"), r.get("is_idle", 0),
              r.get("success", "ok"), r.get("error_code"),
              r.get("profile")) for r in rows])
        con.commit()
    finally:
        con.close()


def active_seconds(db, frm, to, weight=WEIGHT_SECS):
    con = sqlite3.connect(os.path.expanduser(db))
    try:
        n = con.execute(
            "SELECT COUNT(*) FROM samples WHERE ts>=? AND ts<=? AND is_idle=0",
            (frm, to)).fetchone()[0]
    finally:
        con.close()
    return n * weight
