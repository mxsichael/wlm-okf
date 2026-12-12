"""WLM OKF: läsläge och redigeringsläge för grafen.

Läsläge:        grafen, OKF-filerna under /okf/ och /llms.txt. Ingen inloggning.
Redigeringsläge: kräver nyckeln i miljövariabeln OKF_NYCKEL (Michael sätter den själv i .env på meguru).
                 Varje ändring skrivs som human:michael-johansson, loggas i log.md och blir en git-commit.

Kör:  OKF_NYCKEL=... python -I app.py --bundle <bundle-mapp> [--port 8091] [--vard 0.0.0.0]
Kräver: PyYAML, Pillow, git.
"""
import argparse, base64, datetime, hashlib, hmac, http.server, io, json, os, re, secrets, shutil
import subprocess, sys, tempfile, threading, urllib.parse, zipfile

import yaml
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
VERKTYG = os.path.dirname(HERE)
MICHAEL = "human:michael-johansson"
LAS = threading.Lock()
HEMLIG = secrets.token_bytes(32)  # sessioner gäller tills servern startas om
A = None  # argument
VISADE = set()  # bildfiler som får visas i läsläget


# ---------------------------------------------------------------- hjälp
def nu():
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def js(s):
    return json.dumps(s, ensure_ascii=False)


def slug(s):
    s = s.lower()
    for a, b in (("å", "a"), ("ä", "a"), ("ö", "o"), ("é", "e"), ("ü", "u")):
        s = s.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:60] or "begrepp"


def sakert(rel):
    """Bundle-relativ sökväg som /a/b.md -> absolut sökväg, eller None om den pekar utanför."""
    rel = "/" + rel.lstrip("/")
    p = os.path.normpath(os.path.join(A.bundle, rel.lstrip("/")))
    if not p.startswith(os.path.normpath(A.bundle) + os.sep):
        return None
    return p


def las(p):
    t = open(p, encoding="utf-8").read()
    e = t.index("\n---\n", 4)
    return t[4:e], t[e + 5:]


def skriv(p, ft, body):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8", newline="\n").write("---\n" + ft.strip("\n") + "\n---\n" + ("" if body.startswith("\n") else "\n") + body)


def set_key(ft, key, block):
    pat = re.compile(rf"(?m)^{re.escape(key)}:.*(?:\n[ -].*)*")
    if block is None:
        return pat.sub("", ft, count=1).replace("\n\n", "\n")
    return pat.sub(lambda m: block, ft, count=1) if pat.search(ft) else ft.rstrip("\n") + "\n" + block


def lagg_verified(ft, at):
    fm = yaml.safe_load(ft)
    v = fm.get("verified")
    lst = [] if v is None else (v if isinstance(v, list) else [v])
    lst.append({"by": MICHAEL, "at": at})
    return set_key(ft, "verified", "verified:\n" + "\n".join(f'  - {{by: "{e["by"]}", at: "{e["at"]}"}}' for e in lst))


def relativ(fran, till):
    return os.path.relpath(till, os.path.dirname(fran)).replace(os.sep, "/")


def logga(rader):
    lp = os.path.join(A.bundle, "log.md")
    old = open(lp, encoding="utf-8").read() if os.path.exists(lp) else "# Logg\n"
    dag = nu()[:10]
    head, _, tail = old.partition("\n\n")
    if tail.startswith(f"## {dag}\n"):
        tail = tail[len(f"## {dag}\n"):]
    open(lp, "w", encoding="utf-8", newline="\n").write(f"{head}\n\n## {dag}\n" + "\n".join(rader) + "\n" + tail)


def git(*args, check=True):
    return subprocess.run(["git", "-C", A.bundle, *args], capture_output=True, text=True, check=check)


def git_init():
    if not os.path.isdir(os.path.join(A.bundle, ".git")):
        git("init", "-q")
        git("add", "-A")
        commit("Startläge för redigeringsappen")


def commit(msg):
    git("add", "-A")
    r = git("-c", "user.name=Michael Johansson", "-c", "user.email=michael-johansson@wlm.okf",
            "commit", "-q", "-m", msg, check=False)
    if r.returncode == 0 and os.environ.get("OKF_GIT_PUSH") == "1":
        threading.Thread(target=lambda: git("push", "-q", check=False), daemon=True).start()


def bygg():
    """Index, AGENTS, GRANSKA och grafen byggs om efter varje ändring."""
    os.makedirs(A.cache, exist_ok=True)
    r = subprocess.run([sys.executable, "-I", os.path.join(VERKTYG, "efter.py"), A.bundle,
                        os.path.join(A.cache, "graf.html"), "okf/"], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("efter.py misslyckades: " + r.stderr[-800:])
    vis = set()
    for d, ds, fs in os.walk(A.bundle):
        ds[:] = [x for x in ds if not x.startswith(".")]
        for f in fs:
            if not f.endswith(".md"):
                continue
            try:
                fm = yaml.safe_load(las(os.path.join(d, f))[0]) or {}
            except Exception:
                continue
            if fm.get("type") == "Bild" and fm.get("x-wlm-synlighet") == "visas" and fm.get("resource"):
                vis.add(os.path.normpath(os.path.join(d, fm["resource"])))
    VISADE.clear(); VISADE.update(vis)
    return r.stdout


def titel(p):
    try:
        return yaml.safe_load(las(p)[0]).get("title", os.path.basename(p))
    except Exception:
        return os.path.basename(p)


# ---------------------------------------------------------------- redigeringar
def g_godkann(d):
    p = sakert(d["id"]); ft, body = las(p); fm = yaml.safe_load(ft)
    val = d.get("val", "ok"); at = nu()
    ft = lagg_verified(ft, at)
    if fm.get("type") == "Bild" and val != "ok":
        if val not in ("visas", "referens", "bort"):
            raise ValueError("okänt val")
        ft = set_key(ft, "x-wlm-synlighet", f"x-wlm-synlighet: {val}")
        ft = set_key(ft, "x-wlm-taggar", "x-wlm-taggar: " + js([t for t in d.get("taggar", []) if isinstance(t, str)]))
        ft = set_key(ft, "status", "status: " + ("deprecated" if val == "bort" else "stable"))
    elif val == "bort":
        ft = set_key(ft, "status", "status: deprecated")
        ft = set_key(ft, "x-wlm-synlighet", "x-wlm-synlighet: bort")
    elif fm.get("status") == "draft":
        ft = set_key(ft, "status", "status: stable")
    skriv(p, ft, body)
    t = fm.get("title", d["id"])
    return f"Michael {'valde ' + val + ' för' if val != 'ok' else 'godkände'} [{t}]({d['id'].lstrip('/')})."


def g_kommentar(d):
    p = sakert(d["id"]); ft, body = las(p)
    text = d["text"].strip().replace("\r", "")
    if not text:
        raise ValueError("tom kommentar")
    try:
        from zoneinfo import ZoneInfo
        dag = datetime.datetime.now(ZoneInfo("Europe/Stockholm")).strftime("%Y-%m-%d %H:%M")
    except Exception:
        dag = nu()[:16].replace("T", " ") + " UTC"
    rad = f"* {dag} Michael: " + text.replace("\n", "\n  ")
    ny_lucka = None
    if text.rstrip().endswith("?"):
        ny_lucka = ny_lucka_fil(text.split("\n")[0][:90], text, uppstod=p, av=MICHAEL)
        rad += f" → [lucka]({relativ(p, ny_lucka)})"
    if "\n# Kommentarer\n" in body:
        body = body.rstrip("\n") + "\n" + rad + "\n"
    else:
        body = body.rstrip("\n") + "\n\n# Kommentarer\n" + rad + "\n"
    skriv(p, ft, body)
    if ny_lucka:
        rel = "/" + os.path.relpath(ny_lucka, A.bundle).replace(os.sep, "/")
        return f"Michael kommenterade [{titel(p)}]({d['id'].lstrip('/')}) med en fråga, som blev luckan [{titel(ny_lucka)}]({rel.lstrip('/')}).", rel
    return f"Michael kommenterade [{titel(p)}]({d['id'].lstrip('/')})."


def ny_lucka_fil(titel_, text, uppstod=None, foljer=None, av=MICHAEL, status="stable"):
    """Skapar en Lucka. uppstod = begrepp där frågan ställdes; foljer = bud eller lucka den följer av."""
    p = os.path.join(A.bundle, "arbete", "luckor", slug(titel_) + ".md")
    i = 2
    while os.path.exists(p):
        p = os.path.join(A.bundle, "arbete", "luckor", f"{slug(titel_)}-{i}.md"); i += 1
    at = nu()
    rader = ["type: Lucka", "title: " + js(titel_.strip()), "description: " + js(text.strip().split("\n")[0][:200]),
             f"status: {status}", "tags: [lucka]", f"generated: {{by: {js(av)}, at: {js(at)}}}"]
    if av.startswith("human:"):
        rader.append(f"verified:\n  - {{by: {js(av)}, at: {js(at)}}}")
    rader += ["x-wlm-register: lucka", "x-wlm-lucka-status: oppen", "x-wlm-lucktext: " + js(text.strip())]
    kropp = f"\n# Fråga\n{text.strip()}\n"
    if uppstod:
        rader.append("x-wlm-uppstod-i: " + js(relativ(p, uppstod)))
        kropp += f"\n# Uppstod i\n[{titel(uppstod)}]({relativ(p, uppstod)})\n"
    if foljer:
        rader.append("x-wlm-foljer-av: " + js(relativ(p, foljer)))
        kropp += f"\n# Följer av\n[{titel(foljer)}]({relativ(p, foljer)})\n"
    kropp += "\n# Svar\n*Inte besvarat.*\n"
    skriv(p, "\n".join(rader), kropp)
    return p


def g_fyll(d):
    """Michael fyller i en lucka med ett bud. Budet blir eget begrepp; luckan står kvar som fylld.
    Följdluckor (en per rad) skapas som nya luckor som följer av budet."""
    p = sakert(d["id"]); ft, body = las(p); fm = yaml.safe_load(ft)
    if fm.get("type") != "Lucka":
        raise ValueError("bara luckor kan fyllas i")
    text = d.get("text", "").replace("\r", "").strip()
    if not text:
        raise ValueError("budet är tomt")
    at = nu()
    nr = len(fm.get("x-wlm-bud") or []) + 1
    bp = os.path.join(A.bundle, "arbete", "bud", os.path.splitext(os.path.basename(p))[0] + f"-bud{nr}.md")
    bt = "Bud: " + fm.get("title", "")[:80]
    bft = "\n".join(["type: Bud", "title: " + js(bt), "description: " + js(text.split("\n")[0][:200]), "status: stable",
                     f"generated: {{by: {js(MICHAEL)}, at: {js(at)}}}", f"verified:\n  - {{by: {js(MICHAEL)}, at: {js(at)}}}",
                     "x-wlm-register: metod", "x-wlm-pastaende: " + (d.get("pastaende") if d.get("pastaende") in ("dokument", "minne", "tolkning") else "minne"),
                     "x-wlm-fyller: " + js(relativ(bp, p)),
                     "sources:", f"  - {{id: michael, resource: \"redigeringsläget {at[:10]}\", author: {js(MICHAEL)}, last_modified: \"{at[:10]}\"}}"])
    skriv(bp, bft, f"\n{text}[^michael]\n\n# Fyller\n[{fm.get('title')}]({relativ(bp, p)})\n\n[^michael]: Michael i redigeringsläget {at[:10]}\n")
    bud = (fm.get("x-wlm-bud") or []) + [relativ(p, bp)]
    ft = set_key(ft, "x-wlm-bud", "x-wlm-bud: " + js(bud))
    ft = set_key(ft, "x-wlm-lucka-status", "x-wlm-lucka-status: fylld")
    if fm.get("status") == "draft":
        ft = set_key(ft, "status", "status: stable")
    ft = lagg_verified(ft, at)
    rad = f"* {at[:10]}: [{bt}]({relativ(p, bp)})"
    if "*Inte besvarat.*" in body:
        body = body.replace("*Inte besvarat.*", rad, 1)
    elif "\n# Svar\n" in body:
        body = body.replace("\n# Svar\n", "\n# Svar\n" + rad + "\n", 1)
    else:
        body = body.rstrip("\n") + "\n\n# Svar\n" + rad + "\n"
    skriv(p, ft, body)
    nya = []
    for rad_ in [x.strip() for x in d.get("foljdluckor", "").replace("\r", "").split("\n") if x.strip()]:
        nya.append(ny_lucka_fil(rad_[:90], rad_, foljer=bp))
    if nya:
        b2ft, b2 = las(bp)
        b2 = b2.rstrip("\n") + "\n\n# Nya luckor\n" + "".join(f"* [{titel(x)}]({relativ(bp, x)})\n" for x in nya)
        skriv(bp, b2ft, b2)
    rel = "/" + os.path.relpath(bp, A.bundle).replace(os.sep, "/")
    return (f"Michael fyllde i luckan [{fm.get('title')}]({d['id'].lstrip('/')}) med ett bud"
            + ((" och öppnade en ny lucka" if len(nya) == 1 else f" och öppnade {len(nya)} nya luckor") if nya else "") + "."), rel


def g_andra(d):
    p = sakert(d["id"]); ft, body = las(p)
    if "title" in d:
        ft = set_key(ft, "title", "title: " + js(d["title"].strip()))
    if "description" in d:
        ft = set_key(ft, "description", "description: " + js(d["description"].strip()))
    if "body" in d:
        body = "\n" + d["body"].replace("\r", "").strip("\n") + "\n"
    ft = lagg_verified(ft, nu())  # Michael har skrivit/läst texten
    skriv(p, ft, body)
    return f"Michael redigerade [{titel(p)}]({d['id'].lstrip('/')})."


def g_ersatt(d):
    p = sakert(d["id"]); ny = sakert(d["med"])
    if not ny or not os.path.exists(ny):
        raise ValueError("det ersättande begreppet finns inte")
    ft, body = las(p)
    ft = set_key(ft, "status", "status: deprecated")
    ft = set_key(ft, "superseded_by", "superseded_by: " + js(relativ(p, ny)))
    body = body.rstrip("\n") + f"\n\nErsatt {nu()[:10]} av [{titel(ny)}]({relativ(p, ny)}).\n"
    skriv(p, ft, body)
    return f"Michael ersatte [{titel(p)}]({d['id'].lstrip('/')}) med [{titel(ny)}]({d['med'].lstrip('/')})."


KATALOG = {"Lucka": ("arbete/luckor", "lucka"), "Påstående": ("arbete/pastaenden", "metod"),
           "Begrepp": ("arkiv/begrepp", "metod"), "Anteckning": ("arbete/anteckningar", "metod")}


def g_nytt(d):
    typ = d.get("typ", "Anteckning")
    if typ not in KATALOG:
        raise ValueError("okänd typ")
    kat, reg = KATALOG[typ]
    t = d["title"].strip()
    p = os.path.join(A.bundle, kat, slug(t) + ".md")
    i = 2
    while os.path.exists(p):
        p = os.path.join(A.bundle, kat, f"{slug(t)}-{i}.md"); i += 1
    at = nu()
    ft = "\n".join([f"type: {typ}", "title: " + js(t), "description: " + js(d.get("description", "").strip() or t),
                    "status: stable", f"generated: {{by: {js(MICHAEL)}, at: {js(at)}}}",
                    f"verified:\n  - {{by: {js(MICHAEL)}, at: {js(at)}}}", f"x-wlm-register: {reg}"]
                   + (["x-wlm-pastaende: " + d["pastaende"]] if typ == "Påstående" and d.get("pastaende") in ("dokument", "minne", "tolkning") else []))
    lank = ""
    for k in d.get("lankar", []):
        q = sakert(k)
        if q and os.path.exists(q):
            lank += f"* [{titel(q)}]({relativ(p, q)})\n"
    body = "\n" + d.get("text", "").replace("\r", "").strip() + "\n" + (f"\n# Hör ihop med\n{lank}" if lank else "")
    skriv(p, ft, body)
    rel = "/" + os.path.relpath(p, A.bundle).replace(os.sep, "/")
    return f"Michael lade till {typ.lower()} [{t}]({rel.lstrip('/')}).", rel


def g_bild(d):
    rå = base64.b64decode(d["data"].split(",")[-1])
    if len(rå) > 40 * 1024 * 1024:
        raise ValueError("bilden är större än 40 MB")
    sha = hashlib.sha256(rå).hexdigest()
    im = Image.open(io.BytesIO(rå)); im.load()
    im = im.convert("RGB"); im.thumbnail((1600, 1600))
    tumme = os.path.join(A.bundle, "bilder", sha[:2], sha[:16] + ".jpg")
    os.makedirs(os.path.dirname(tumme), exist_ok=True)
    im.save(tumme, "JPEG", quality=85)
    namn = os.path.basename(d.get("filnamn") or "bild.jpg")
    t = (d.get("title") or namn).strip()
    p = os.path.join(A.bundle, "arkiv", "bilder", f"{slug(os.path.splitext(namn)[0])}-{sha[:8]}.md")
    synl = d.get("synlighet", "visas")
    if synl not in ("visas", "referens"):
        synl = "visas"
    at = nu()
    taggar = [x for x in d.get("taggar", []) if isinstance(x, str)]
    ft = "\n".join(["type: Bild", "title: " + js(t), "description: " + js(d.get("description", "").strip() or t),
                    "resource: " + js(relativ(p, tumme)), "status: stable",
                    f"generated: {{by: {js(MICHAEL)}, at: {js(at)}}}", f"verified:\n  - {{by: {js(MICHAEL)}, at: {js(at)}}}",
                    "x-wlm-register: dokumentation", f"x-wlm-synlighet: {synl}", f"x-wlm-sha256: {sha}",
                    "x-wlm-originalnamn: " + js(namn), "x-wlm-taggar: " + js(taggar)]
                   + (["x-wlm-arkivsokvag: " + js(d["arkivsokvag"].strip())] if d.get("arkivsokvag", "").strip() else []))
    lank = ""
    for k in d.get("lankar", []):
        q = sakert(k)
        if q and os.path.exists(q):
            lank += f"* [{titel(q)}]({relativ(p, q)})\n"
    body = (f"\n![{t}]({relativ(p, tumme)})\n\n{d.get('text', '').strip()}\n"
            + (f"\n# Visar\n{lank}" if lank else "") + f"\n# Fil\nUppladdad av Michael {at[:10]} som `{namn}`, webbkopia {im.size[0]}×{im.size[1]} px.\n")
    skriv(p, ft, body)
    rel = "/" + os.path.relpath(p, A.bundle).replace(os.sep, "/")
    return f"Michael lade till bilden [{t}]({rel.lstrip('/')}).", rel


def g_paket(d):
    """Zip från en skrivtråd: filer med sökvägar som i bundlen. Nya filer läggs till, befintliga skrivs över
    (git har den gamla versionen kvar). index.md och log.md hoppas över; log_tillagg.md förs in i loggen."""
    rå = base64.b64decode(d["data"].split(",")[-1])
    z = zipfile.ZipFile(io.BytesIO(rå))
    namn = [n for n in z.namelist() if not n.endswith("/")]
    rot = os.path.commonpath(namn) if len(namn) > 1 else os.path.dirname(namn[0])
    nya, andrade, hoppade, logg = [], [], [], []
    for n in namn:
        r = n[len(rot):].lstrip("/") if rot and n.startswith(rot + "/") else n
        b = os.path.basename(r)
        if b == "log_tillagg.md":
            logg += [l for l in z.read(n).decode("utf-8").splitlines() if l.startswith("* ")]
            continue
        if b in ("index.md", "log.md", "README.md", "README.txt") or b.startswith(".") or not (r.endswith(".md") or r.endswith(".jpg")):
            hoppade.append(r); continue
        p = sakert(r)
        if not p:
            hoppade.append(r); continue
        (andrade if os.path.exists(p) else nya).append(r)
        if not d.get("forhandsgranska"):
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "wb").write(z.read(n))
    if d.get("forhandsgranska"):
        return {"nya": nya, "andrade": andrade, "hoppade": hoppade, "loggrader": len(logg)}
    if logg:
        logga(logg)
    return f"Michael förde in paketet {d.get('filnamn', 'zip')}: {len(nya)} nya och {len(andrade)} ändrade filer.", {"nya": nya, "andrade": andrade, "hoppade": hoppade}


ATGARDER = {"fyll": g_fyll, "godkann": g_godkann, "kommentar": g_kommentar, "andra": g_andra, "ersatt": g_ersatt,
            "nytt": g_nytt, "bild": g_bild, "paket": g_paket}


# ---------------------------------------------------------------- webb
def graf(full):
    """Grafen. I läsläget tas bildförslag och bortvalda bilder bort ur datat."""
    h = open(os.path.join(A.cache, "graf.html"), encoding="utf-8").read()
    if full:
        return h
    m = re.search(r"const DATA = (.*);\n", h)
    d = json.loads(m.group(1).replace("<\\/", "</"))
    ute = {n["id"] for n in d["nodes"] if n["type"] == "Bild" and (n.get("synl") or "forslag") in ("forslag", "bort")}
    d["nodes"] = [n for n in d["nodes"] if n["id"] not in ute]
    d["links"] = [l for l in d["links"] if l["s"] not in ute and l["t"] not in ute]
    for n in d["nodes"]:
        if n["type"] == "Bild" and n.get("synl") != "visas":
            n["img"] = None
    ny = json.dumps(d, ensure_ascii=False).replace("</", "<\\/")
    return h[:m.start(1)] + ny + h[m.end(1):]


def token():
    t = str(int(datetime.datetime.now().timestamp()) + 12 * 3600)
    return t + "." + hmac.new(HEMLIG, t.encode(), "sha256").hexdigest()


def giltig(tok):
    try:
        t, s = tok.split(".")
        return hmac.compare_digest(s, hmac.new(HEMLIG, t.encode(), "sha256").hexdigest()) and int(t) > datetime.datetime.now().timestamp()
    except Exception:
        return False


TYPER = {".md": "text/markdown; charset=utf-8", ".jpg": "image/jpeg", ".csv": "text/csv; charset=utf-8",
         ".html": "text/html; charset=utf-8", ".txt": "text/plain; charset=utf-8", ".js": "text/javascript; charset=utf-8"}


class H(http.server.BaseHTTPRequestHandler):
    server_version = "WlmOKF/0.1"

    def log_message(self, f, *a):
        sys.stderr.write("%s %s\n" % (self.log_date_time_string(), f % a))

    def redigerar(self):
        c = self.headers.get("Cookie", "")
        m = re.search(r"okfsession=([0-9a-f.]+)", c)
        return bool(m and giltig(m.group(1)))

    def svara(self, kod, data, typ="application/json; charset=utf-8", extra=()):
        if not isinstance(data, bytes):
            data = (json.dumps(data, ensure_ascii=False) if typ.startswith("application/json") else data).encode("utf-8")
        self.send_response(kod)
        self.send_header("Content-Type", typ)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Robots-Tag", "noindex")
        self.send_header("Cache-Control", "no-store")
        for k, v in extra:
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def fil(self, p):
        if not p or not os.path.isfile(p):
            return self.svara(404, "Finns inte", "text/plain; charset=utf-8")
        self.svara(200, open(p, "rb").read(), TYPER.get(os.path.splitext(p)[1], "application/octet-stream"))

    def do_GET(self):
        u = urllib.parse.urlparse(self.path).path
        if u in ("/", "/index.html"):
            return self.svara(200, graf(self.redigerar()), "text/html; charset=utf-8")
        if u == "/redigera.js":
            return self.fil(os.path.join(HERE, "redigera.js"))
        if u == "/llms.txt":
            return self.svara(200, LLMS, "text/plain; charset=utf-8")
        if u == "/api/jag":
            return self.svara(200, {"redigera": self.redigerar(), "nyckel_satt": bool(os.environ.get("OKF_NYCKEL"))})
        if u == "/api/historik":
            r = git("log", "-n", "60", "--date=iso-strict", "--pretty=%h\t%ad\t%s", check=False)
            return self.svara(200, [dict(zip(("id", "at", "msg"), l.split("\t", 2))) for l in r.stdout.splitlines()])
        if u == "/api/zip":
            if not self.redigerar():
                return self.svara(403, {"fel": "logga in först"})
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
                for d, ds, fs in os.walk(A.bundle):
                    ds[:] = [x for x in ds if not x.startswith(".")]
                    for f in fs:
                        p = os.path.join(d, f)
                        z.write(p, "okf_wlm/" + os.path.relpath(p, A.bundle).replace(os.sep, "/"))
            return self.svara(200, buf.getvalue(), "application/zip",
                              [("Content-Disposition", f'attachment; filename="okf_wlm_{nu()[:10]}.zip"')])
        if u.startswith("/okf/"):
            r = urllib.parse.unquote(u[5:])
            if r.endswith("/") or r == "":
                r += "index.md"
            p = sakert(r)
            if p and any(s.startswith(".") for s in r.split("/")):
                p = None
            if p and not self.redigerar() and p.endswith(".jpg") and os.path.normpath(p) not in VISADE:
                p = None
            if p and not self.redigerar():  # läsläge: inte bildförslag eller bortvalda bilder
                if r.endswith(".md") and os.path.isfile(p):
                    try:
                        fm = yaml.safe_load(las(p)[0]) or {}
                        if fm.get("type") == "Bild" and fm.get("x-wlm-synlighet", "forslag") in ("forslag", "bort"):
                            p = None
                    except Exception:
                        pass
            return self.fil(p)
        self.svara(404, "Finns inte", "text/plain; charset=utf-8")

    def do_POST(self):
        u = urllib.parse.urlparse(self.path).path
        if self.headers.get("X-Wlm") != "1":  # enkel CSRF-spärr: bara vår egen sida sätter rubriken
            return self.svara(403, {"fel": "saknar X-Wlm"})
        n = int(self.headers.get("Content-Length") or 0)
        if n > 60 * 1024 * 1024:
            return self.svara(413, {"fel": "för stort"})
        try:
            d = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            return self.svara(400, {"fel": "trasig JSON"})
        if u == "/api/logga_in":
            ratt = os.environ.get("OKF_NYCKEL", "")
            if ratt and hmac.compare_digest(str(d.get("nyckel", "")).encode(), ratt.encode()):
                return self.svara(200, {"ok": True}, extra=[("Set-Cookie", f"okfsession={token()}; HttpOnly; SameSite=Strict; Path=/; Max-Age=43200")])
            return self.svara(403, {"fel": "fel nyckel"})
        if u == "/api/logga_ut":
            return self.svara(200, {"ok": True}, extra=[("Set-Cookie", "okfsession=; Path=/; Max-Age=0")])
        if not u.startswith("/api/") or u[5:] not in ATGARDER:
            return self.svara(404, {"fel": "okänd åtgärd"})
        if not self.redigerar():
            return self.svara(403, {"fel": "logga in först"})
        for k in ("id", "med"):
            if k in d and (not sakert(d[k]) or not os.path.isfile(sakert(d[k]))):
                return self.svara(400, {"fel": f"finns inte: {d[k]}"})
        with LAS:
            try:
                res = ATGARDER[u[5:]](d)
                if isinstance(res, dict):  # förhandsgranskning
                    return self.svara(200, res)
                rad, extra = (res, None) if isinstance(res, str) else res
                logga(["* **Update**: " + rad + " (redigeringsläget)"])
                bygg()
                commit(re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", rad))
                return self.svara(200, {"ok": True, "logg": rad, "id": extra if isinstance(extra, str) else None, "info": extra if isinstance(extra, dict) else None})
            except Exception as e:
                git("checkout", "--", ".", check=False)
                git("clean", "-fdq", check=False)
                return self.svara(400, {"fel": f"{type(e).__name__}: {e}"})


LLMS = """# WLM, Wandering Landscape Machine (Michael Johansson och Andreas Siess)

> Kunskapsbank i Open Knowledge Format (OKF v0.3) om forsknings- och konstprojektet Wandering Landscape Machine (WLM). Börja i /okf/index.md och läs /okf/AGENTS.md.

- [Bundlens startsida](/okf/index.md)
- [Läsanvisning för LLM:er](/okf/AGENTS.md)
- [Ändringslogg](/okf/log.md)
"""


def main():
    global A
    ap = argparse.ArgumentParser()
    ap.add_argument("--bundle", required=True)
    ap.add_argument("--cache", default=None)
    ap.add_argument("--port", type=int, default=8091)
    ap.add_argument("--vard", default="0.0.0.0")
    A = ap.parse_args()
    A.bundle = os.path.abspath(A.bundle)
    A.cache = os.path.abspath(A.cache or os.path.join(tempfile.gettempdir(), "okf_cache"))
    if not os.environ.get("OKF_NYCKEL"):
        print("OBS: OKF_NYCKEL är inte satt. Bara läsläge fungerar.", file=sys.stderr)
    git_init()
    print(bygg().splitlines()[0])
    commit("Index och graf byggda vid start")
    srv = http.server.ThreadingHTTPServer((A.vard, A.port), H)
    print(f"WLM OKF på http://{A.vard}:{A.port}/  bundle {A.bundle}")
    srv.serve_forever()


if __name__ == "__main__":
    main()
