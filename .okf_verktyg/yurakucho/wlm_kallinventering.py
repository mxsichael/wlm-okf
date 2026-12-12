"""WLM-källinventering (endast rapport): vilka författare, verk och citat texterna i WLM-arkivet hänvisar till.

  python -I wlm_kallinventering.py --config E:\\agents\\wlm\\config\\settings_wlm.json

För varje textfil (docx, pdf, odt, pptx, txt, md) extraheras texten (cache i state\\wlm_arkivtext_kallor.sqlite).
Kopior med samma text hoppas över. Ollama-modellen får varje bit och svarar med JSON-rader; varje citat kontrolleras
mot den extraherade texten (rapidfuzz partial_ratio >= min_likhet) och rader som inte går att belägga tas bort.
Skriver arkivkallor_<datum>.csv och arkivkallor_<datum>.md. Ändrar aldrig något i arkivet.
Körs inkrementellt: bara nya eller ändrade filer skickas till modellen, rapporten omfattar alla rader.
"""
import argparse, csv, hashlib, json, re, sqlite3, time, zipfile, html
from collections import Counter, defaultdict
from pathlib import Path

import sys as _s, os as _o; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__)))
from wlm_gemensamt import arkiv_finns, idag, las_config, skrivbar, toppmapp, vandra

import requests
from rapidfuzz import fuzz

TEXT = {".docx", ".pdf", ".odt", ".pptx", ".txt", ".md"}
PROMPT = """Du läser ett utdrag ur en text i ett konstnärligt forskningsprojekt (Wandering Landscape Machine).
Lista varje hänvisning till en annan författare, konstnär eller ett verk. Svara bara med JSON:
{"rader": [{"forfattare": "...", "verk": "... eller tomt", "ar": "... eller tomt",
  "slag": "namngiven" | "citerad utan källa" | "omnämnd",
  "citat": "ordagrann mening ur utdraget där hänvisningen står"}]}
"namngiven" = med källhänvisning eller referens, "citerad utan källa" = citat utan referens, "omnämnd" = bara namnet.
Hitta inte på något. Är utdraget utan hänvisningar: {"rader": []}.

UTDRAG:
"""


def extrahera(p):
    e = p.suffix.lower()
    if e == ".docx":
        import docx
        d = docx.Document(str(p))
        return "\n".join([x.text for x in d.paragraphs] + [" | ".join(c.text for c in r.cells) for t in d.tables for r in t.rows])
    if e == ".pptx":
        from pptx import Presentation
        out = []
        for s in Presentation(str(p)).slides:
            out += [sh.text_frame.text for sh in s.shapes if sh.has_text_frame]
            if s.has_notes_slide:
                out.append(s.notes_slide.notes_text_frame.text)
        return "\n".join(out)
    if e == ".odt":
        with zipfile.ZipFile(p) as z:
            x = z.read("content.xml").decode("utf-8", "replace")
        return html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"</text:p>|<text:line-break/>", "\n", x)))
    if e == ".pdf":
        from pypdf import PdfReader
        return "\n".join((pg.extract_text() or "") for pg in PdfReader(str(p)).pages[:60])
    return p.read_text("utf-8", "replace")


def bitar(t, n):
    stycken, cur = [s for s in re.split(r"\n\s*\n|\n", t) if s.strip()], ""
    for s in stycken:
        if len(cur) + len(s) > n and cur:
            yield cur; cur = ""
        cur += s + "\n"
    if cur.strip():
        yield cur


def fraga(c, text):
    r = requests.post(c["ollama"].rstrip("/") + "/api/chat", timeout=900, json={
        "model": c["modell"], "stream": False, "format": "json", "think": False,
        "options": {"num_ctx": 16384, "temperature": 0},
        "messages": [{"role": "user", "content": PROMPT + text}]})
    r.raise_for_status()
    try:
        return json.loads(r.json()["message"]["content"]).get("rader", [])
    except (ValueError, KeyError, AttributeError):
        return []


ap = argparse.ArgumentParser()
ap.add_argument("--config", required=True)
a = ap.parse_args()
c = las_config(a.config)
arkiv_finns(c)
k = c.get("kallinventering", {})
t0 = time.time()
db = sqlite3.connect(skrivbar(c, Path(c["tillstand"]) / "wlm_arkivtext_kallor.sqlite"))
db.executescript("""create table if not exists fil (path text primary key, size int, mtime real, texthash text, status text);
create table if not exists rad (texthash text, forfattare text, verk text, ar text, slag text, citat text);""")
kand = {r[0]: r[1:] for r in db.execute("select path, size, mtime, texthash, status from fil")}
klara = {r[0] for r in db.execute("select distinct texthash from fil where status='klar'")}

behandlade = olasbara = kopior = borttagna = 0
for p in vandra(c):
    if p.suffix.lower() not in TEXT or "Steinberg" in p.parts:
        continue
    try:
        st = p.stat()
    except OSError:
        continue
    g = kand.get(str(p))
    if g and g[0] == st.st_size and abs(g[1] - st.st_mtime) < 1 and g[3] in ("klar", "oläsbar", "kopia"):
        continue
    if behandlade >= k.get("max_filer_per_korning", 400):
        break
    try:
        t = extrahera(p)
    except Exception:
        t = ""
    if len(t.strip()) < 200:
        db.execute("insert or replace into fil values (?,?,?,?,?)", (str(p), st.st_size, st.st_mtime, "", "oläsbar")); olasbara += 1; continue
    th = hashlib.sha256(re.sub(r"\s+", " ", t).encode()).hexdigest()
    if th in klara:
        db.execute("insert or replace into fil values (?,?,?,?,?)", (str(p), st.st_size, st.st_mtime, th, "kopia")); kopior += 1; continue
    db.execute("delete from rad where texthash=?", (th,))
    rader = []
    for b in bitar(t, k.get("max_tecken_per_bit", 6000)):
        try:
            rader = fraga(c, b)
        except requests.RequestException as e:
            print("Ollama svarade inte:", e); rader = None; break
        for r in rader:
            cit = str(r.get("citat", "")).strip()
            if not r.get("forfattare") or not cit or fuzz.partial_ratio(cit, b) < k.get("min_likhet", 90):
                borttagna += 1; continue
            db.execute("insert into rad values (?,?,?,?,?,?)", (th, str(r["forfattare"]).strip(), str(r.get("verk", "")).strip(),
                                                                   str(r.get("ar", "")).strip(), str(r.get("slag", "omnämnd")), cit[:500]))
    if rader is None:
        break
    db.execute("insert or replace into fil values (?,?,?,?,?)", (str(p), st.st_size, st.st_mtime, th, "klar"))
    klara.add(th); behandlade += 1
    db.commit()
db.commit()

# rapport över allt som finns i tillståndet
filer = defaultdict(list)
for path, th in db.execute("select path, texthash from fil where status in ('klar','kopia')"):
    filer[th].append(path)
rows = [(r, filer.get(r[0], [""])[0]) for r in db.execute("select texthash, forfattare, verk, ar, slag, citat from rad")]
ut = Path(c["rapporter_lokalt"]); d = idag()
with open(skrivbar(c, ut / f"arkivkallor_{d}.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f, delimiter=";"); w.writerow(["forfattare", "verk", "ar", "slag", "citat", "fil", "toppmapp"])
    for r, p in rows:
        w.writerow([r[1], r[2], r[3], r[4], r[5], p, toppmapp(c, p) if p else ""])
forf = Counter(r[1] for r, _ in rows)
verk = defaultdict(set); ffil = defaultdict(set)
for r, p in rows:
    if r[2]: verk[r[1]].add(r[2])
    ffil[r[1]].add(p)
slag = Counter(r[4] for r, _ in rows)
st = dict(db.execute("select status, count(*) from fil group by status").fetchall())
md = [f"# Källor och citat i WLM-arkivet – {d}", "", f"- Arkiv: `{c['arkiv']}`", "- Endast rapport. Ingenting i arkivet har ändrats.",
      f"- Modell: {c['modell']}. Varje citat är kontrollerat mot den extraherade texten (rapidfuzz ≥ {k.get('min_likhet', 90)}).",
      f"- Den här körningen: {behandlade} nya filer, {kopior} kopior hoppades över, {olasbara} oläsbara, {borttagna} rader borttagna vid kontroll, {(time.time() - t0) / 60:.1f} min", "",
      "## Totalt", "", "| | |", "|---|---|", f"| Filer behandlade (unika texter) | {st.get('klar', 0)} |",
      f"| Kopior som hoppades över | {st.get('kopia', 0)} |", f"| Oläsbara / för lite text | {st.get('oläsbar', 0)} |",
      f"| Rader (belagda) | {len(rows)} |", "| – " + " / ".join(slag) + " | " + " / ".join(str(v) for v in slag.values()) + " |", "",
      "## Författare", "", "| författare | omnämnanden | verk | filer |", "|---|---|---|---|"]
for n, cnt in forf.most_common(150):
    md.append(f"| {n} | {cnt} | {'; '.join(sorted(verk[n]))[:200]} | {len(ffil[n])} |")
open(skrivbar(c, ut / f"arkivkallor_{d}.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
print(f"{behandlade} filer behandlade, {len(rows)} belagda rader totalt.")
