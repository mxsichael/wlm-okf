"""Luckagentens arkivdel (yurakucho). Läser arkivet, skriver aldrig i det.

1. Bygger/uppdaterar ett fulltextindex (SQLite FTS5) över arkivets texter (bara ändrade filer läses om).
2. Hämtar öppna luckor via luckagent.py lista --kalla arkiv.
3. För varje lucka: den lokala modellen föreslår sökord, indexet ger textstycken, modellen sammanställer
   UNDERLAG (inte svar) med hänvisning till stycken. Inget hittat registreras också.
4. Skriver förslagen med luckagent.py skriv.

  python -I luckagent_arkiv.py --bundle E:\\agents\\wlm-okf --arkiv "H:\\wlm"
         --index E:\\agents\\state\\arkivtext.sqlite [--modell gemma4:31b] [--max 5] [--bara-index]
"""
import argparse, json, os, re, sqlite3, subprocess, sys, tempfile, time, urllib.request, zipfile
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
TEXT = {".txt", ".md", ".htm", ".html", ".rtf", ".docx", ".odt", ".pdf", ".doc", ".csv"}
MAXBYTE = 30 * 1024 * 1024


# ------------------------------------------------------------ textutdrag
def xmltext(b):
    t = re.sub(rb"<(/w:p|/text:p|text:line-break|w:br)[^>]*>", b"\n", b)
    t = re.sub(rb"<[^>]+>", b"", t).decode("utf-8", "ignore")
    return re.sub(r"&(amp|lt|gt|quot|apos);", lambda m: {"amp": "&", "lt": "<", "gt": ">", "quot": '"', "apos": "'"}[m.group(1)], t)


def avkoda(b):
    for enc in ("utf-8", "cp1252", "latin-1"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            pass
    return b.decode("latin-1", "ignore")


def utdrag(p):
    ext = os.path.splitext(p)[1].lower()
    if ext == ".docx":
        with zipfile.ZipFile(p) as z:
            return xmltext(z.read("word/document.xml"))
    if ext == ".odt":
        with zipfile.ZipFile(p) as z:
            return xmltext(z.read("content.xml"))
    if ext == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError:
            return ""
        return "\n".join((pg.extract_text() or "") for pg in PdfReader(p).pages[:200])
    b = open(p, "rb").read()
    if ext == ".doc":  # gamla Word: plocka läsbara textsjok
        t = avkoda(b)
        return "\n".join(x for x in re.findall(r"[\wåäöÅÄÖéü .,;:!?()'\"\-–]{40,}", t))
    t = avkoda(b)
    if ext in (".htm", ".html"):
        t = re.sub(r"(?is)<(script|style).*?</\1>", "", t); t = re.sub(r"<[^>]+>", " ", t)
    if ext == ".rtf":
        t = re.sub(r"\\[a-z]+-?\d* ?|[{}]", "", t)
    return t


def stycken(t, n=1200):
    t = re.sub(r"[ \t]+", " ", t)
    delar, cur = [], ""
    for para in re.split(r"\n\s*\n|\n", t):
        para = para.strip()
        if not para:
            continue
        if len(cur) + len(para) > n and cur:
            delar.append(cur); cur = ""
        cur += para + "\n"
    if cur.strip():
        delar.append(cur)
    return delar


def indexera(a):
    db = sqlite3.connect(a.index)
    db.execute("CREATE TABLE IF NOT EXISTS fil(sokvag TEXT PRIMARY KEY, mtime REAL, storlek INT)")
    db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS st USING fts5(sokvag UNINDEXED, nr UNINDEXED, text, tokenize='unicode61 remove_diacritics 2')")
    kanda = {r[0]: (r[1], r[2]) for r in db.execute("SELECT sokvag, mtime, storlek FROM fil")}
    sedda, nya, fel = set(), 0, 0
    for d, ds, fs in os.walk(a.arkiv):
        ds[:] = [x for x in ds if not x.startswith(".") and x not in ("#recycle", "@eaDir")]
        for f in fs:
            if os.path.splitext(f)[1].lower() not in TEXT or f.startswith("~$"):
                continue
            p = os.path.join(d, f)
            try:
                s = os.stat(p)
            except OSError:
                continue
            sedda.add(p)
            if s.st_size > MAXBYTE or kanda.get(p) == (s.st_mtime, s.st_size):
                continue
            try:
                t = utdrag(p)
            except Exception:
                fel += 1; t = ""
            db.execute("DELETE FROM st WHERE sokvag=?", (p,))
            for i, s_ in enumerate(stycken(t)):
                db.execute("INSERT INTO st(sokvag, nr, text) VALUES(?,?,?)", (p, i, s_))
            db.execute("INSERT OR REPLACE INTO fil VALUES(?,?,?)", (p, s.st_mtime, s.st_size))
            nya += 1
            if nya % 200 == 0:
                db.commit(); print("indexerat", nya, flush=True)
    for p in set(kanda) - sedda:
        db.execute("DELETE FROM st WHERE sokvag=?", (p,)); db.execute("DELETE FROM fil WHERE sokvag=?", (p,))
    db.commit()
    print(f"index: {nya} nya/ändrade filer, {fel} kunde inte läsas, {len(sedda)} textfiler totalt")
    return db


# ------------------------------------------------------------ modell
def ollama(a, prompt, schema):
    body = {"model": a.modell, "stream": False, "format": schema, "think": False, "options": {"temperature": 0.2, "num_ctx": 16384},
            "messages": [{"role": "user", "content": prompt}]}
    req = urllib.request.Request(a.ollama + "/api/chat", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=900) as r:
        return json.loads(json.loads(r.read())["message"]["content"])


SOK = {"type": "object", "properties": {"sokord": {"type": "array", "items": {"type": "string"}}}, "required": ["sokord"]}
UND = {"type": "object", "properties": {
    "relevant": {"type": "boolean"}, "sammanfattning": {"type": "string"},
    "fynd": {"type": "array", "items": {"type": "object", "properties": {"nr": {"type": "integer"}, "text": {"type": "string"}}, "required": ["nr", "text"]}},
    "besvarar": {"type": "string", "enum": ["nej", "delvis", "ja"]}, "kommentar": {"type": "string"}},
    "required": ["relevant", "sammanfattning", "fynd", "besvarar", "kommentar"]}


def fts(ord_):
    t = []
    for o in ord_:
        o = re.sub(r'["*^:()]', " ", o).strip()
        if len(o) >= 3:
            t.append('"' + o + '"')
    # fraser söks exakt; lägg också till de enskilda orden så att "Davis Mankiewicz" hittar texter där de inte står intill varandra
    for o in ord_:
        for w in re.sub(r'["*^:()]', " ", o).split():
            if len(w) >= 4 and not w.isdigit() and '"' + w + '"' not in t:
                t.append('"' + w + '"')
    return " OR ".join(t[:24])


def en_lucka(a, db, u):
    q = ollama(a, f"""Du hjälper till att leta i konstnären Michael Johanssons arkiv Wandering Landscape Machine (WLM), som han gör tillsammans med Andreas Siess.
En öppen fråga (lucka) i hans kunskapsgraf:
FRÅGA: {u['fraga']}
SAMMANHANG: {u.get('sammanhang') or '-'}
Ge 6–10 sökord eller korta fraser för fulltextsökning i arkivet (texter på svenska och engelska, 1997–2026):
egennamn, platser, verktitlar, årtal, båda språken där det passar. Svara som JSON.""", SOK)
    rader = []
    if fts(q["sokord"]):
        rader = db.execute("SELECT sokvag, nr, text FROM st WHERE st MATCH ? ORDER BY bm25(st) LIMIT 40", (fts(q["sokord"]),)).fetchall()
    valda, perfil, sett = [], {}, set()
    for p, nr, text in rader:
        if perfil.get(p, 0) >= 2:
            continue
        nyckel = re.sub(r"\s+", " ", text[:400]).strip().lower()  # samma text i flera arkivkopior
        if nyckel in sett:
            continue
        sett.add(nyckel)
        perfil[p] = perfil.get(p, 0) + 1; valda.append((p, text))
        if len(valda) >= 10:
            break
    if not valda:
        return {"typ": "inget", "lucka": u["lucka"], "kommentar": f"Arkivsökning på {', '.join(q['sokord'])} gav inga träffar."}
    texter = "\n\n".join(f"[{i}] ({os.path.relpath(p, a.arkiv)})\n{t[:1100]}" for i, (p, t) in enumerate(valda))
    s = ollama(a, f"""Du sammanställer UNDERLAG till en öppen fråga i Michael Johanssons kunskapsgraf. Du svarar INTE på frågan; Michael fyller i den själv.
Använd bara de numrerade textstyckena nedan. Hitta inte på något. Om inget stycke berör frågan: relevant=false och förklara kort i kommentar.
För varje relevant stycke: en mening på svenska om vad det säger som rör frågan (citera gärna kort), med styckets nummer.
Skriv inte styckenas nummer i texten, ange dem bara i fältet nr. Om flera stycken säger samma sak, gör ett enda fynd.
besvarar: "ja" bara om ett stycke uttryckligen besvarar hela frågan; "delvis" om det besvarar en del; annars "nej" (bara sammanhang).
FRÅGA: {u['fraga']}
SAMMANHANG: {u.get('sammanhang') or '-'}

TEXTSTYCKEN:
{texter}""", UND)
    if not s.get("relevant") or not s.get("fynd"):
        return {"typ": "inget", "lucka": u["lucka"], "kommentar": (s.get("kommentar") or "Inga relevanta stycken.") + f" Sökord: {', '.join(q['sokord'])}."}
    rens = lambda x: re.sub(r"\s*\(?\b(?:stycke|stycken|textstycke)?\s*\[\d+(?:,\s*\d+)*\]\)?", "", x).strip()
    grupper = {}  # samma mening (eller samma meningsinnehåll) ur flera utkast blir ett fynd med flera källor
    for f in s["fynd"]:
        if not (0 <= f["nr"] < len(valda)):
            continue
        p = valda[f["nr"]][0]
        try:
            dat = datetime.fromtimestamp(os.stat(p).st_mtime, timezone.utc).strftime("%Y-%m-%d")
        except OSError:
            dat = None
        k = {"titel": os.path.basename(p), "arkivsokvag": p, **({"datum": dat} if dat else {})}
        text = rens(f["text"])
        nyck = re.sub(r"\W+", " ", text.lower()).strip()[:80]
        g = grupper.setdefault(nyck, {"text": text, "kallor": []})
        if p not in [x["arkivsokvag"] for x in g["kallor"]]:
            g["kallor"].append(k)
    fynd = list(grupper.values())
    sak = {"ja": "hog" if sum(len(g["kallor"]) for g in fynd) > 1 else "medel", "delvis": "medel"}.get(s.get("besvarar"), "lag")
    return {"typ": "underlag", "lucka": u["lucka"], "sammanfattning": rens(s["sammanfattning"]), "sakerhet": sak, "fynd": fynd}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bundle", required=True); ap.add_argument("--arkiv", required=True); ap.add_argument("--index", required=True)
    ap.add_argument("--modell", default="gemma4:31b"); ap.add_argument("--ollama", default="http://127.0.0.1:11434")
    ap.add_argument("--max", type=int, default=5); ap.add_argument("--maskin", default="yurakucho"); ap.add_argument("--bara-index", action="store_true")
    a = ap.parse_args()
    b, ar = os.path.abspath(a.bundle), os.path.abspath(a.arkiv)
    if b.lower().startswith(ar.lower()):
        raise SystemExit("bundlen får inte ligga i arkivet")
    db = indexera(a)
    if a.bara_index:
        return
    upp = json.loads(subprocess.run([sys.executable, "-I", "-X", "utf8", os.path.join(HERE, "luckagent.py"), "lista", "--bundle", b, "--kalla", "arkiv", "--max", str(a.max)],
                                    capture_output=True, text=True, check=True, encoding="utf-8").stdout)
    svar = []
    for u in upp:
        if u["typ"] != "underlag":
            continue
        t0 = time.time()
        try:
            svar.append(en_lucka(a, db, u))
        except Exception as e:
            print("fel för", u["lucka"], e)
        print(f"{u['lucka']}: {svar[-1]['typ'] if svar else '-'} ({time.time() - t0:.0f} s)", flush=True)
    if svar:
        fd, tmp = tempfile.mkstemp(suffix=".json"); os.close(fd)
        json.dump(svar, open(tmp, "w", encoding="utf-8", newline="\n"), ensure_ascii=False)
        subprocess.run([sys.executable, "-I", "-X", "utf8", os.path.join(HERE, "luckagent.py"), "skriv", "--bundle", b, "--kalla", "arkiv",
                        "--av", f"{a.maskin}/{a.modell}", "--in", tmp], check=True)
        os.remove(tmp)


if __name__ == "__main__":
    main()
