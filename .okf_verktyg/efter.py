# Läser en OKF-bundle, skriver index.md, log.md, AGENTS.md, GRANSKA.md, studio/ting_forslag.csv,
# validerar mot OKF v0.3 (förenklat) och bygger en fristående grafvy. Kör: python3 -I efter.py <bundle> <graf.html>
import sys, os, re, json, csv, posixpath, datetime
import yaml

ROOT, HTML = sys.argv[1], sys.argv[2]
PREFIX = sys.argv[3] if len(sys.argv) > 3 else os.path.basename(os.path.normpath(ROOT)) + "/"
RESERVED = {"index.md", "log.md"}

def read(p):
    t = open(p, encoding="utf-8").read()
    if not t.startswith("---\n"):
        return None, t
    end = t.index("\n---\n", 4)
    return yaml.safe_load(t[4:end]), t[end + 5:]

concepts = {}
for d, _, fs in os.walk(ROOT):
    for f in fs:
        if not f.endswith(".md") or f in RESERVED or f.startswith(".") or f in ("AGENTS.md", "GRANSKA.md", "README.md"):
            continue
        p = os.path.join(d, f)
        rel = "/" + os.path.relpath(p, ROOT).replace(os.sep, "/")
        fm, body = read(p)
        if fm and fm.get("type"):
            concepts[rel] = (fm, body)

def resolve(frm, target):
    if re.match(r"^[a-z][a-z0-9+.-]*:", target):
        return None
    target = target.split("#")[0]
    if not target:
        return None
    base = "/" if target.startswith("/") else posixpath.dirname(frm)
    r = posixpath.normpath(posixpath.join(base, target))
    if target.endswith("/"):
        r = r + "/index.md"
    return r

def ts(v):
    if v is None: return None
    if isinstance(v, datetime.datetime): return v.replace(tzinfo=v.tzinfo or datetime.timezone.utc)
    if isinstance(v, datetime.date): return datetime.datetime(v.year, v.month, v.day, tzinfo=datetime.timezone.utc)
    s = str(v)
    if len(s) == 10: s += "T00:00:00Z"
    return datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))

def tier(fm):
    g = fm.get("generated") or {}
    gat = ts(g.get("at")) if isinstance(g, dict) else None
    v = fm.get("verified") or []
    if isinstance(v, dict): v = [v]
    cur = [e for e in v if isinstance(e, dict) and e.get("by") and e.get("at") and (gat is None or ts(e["at"]) >= gat)]
    if any(str(e["by"]).startswith("human:") for e in cur): return "granskad av människa"
    if cur: return "maskinbekräftad"
    return "overifierad"

warnings, edges = [], []
LINK = re.compile(r"(?<!!)\[([^\]]*)\]\(([^)\s]+)\)")
FOOT = re.compile(r"\[\^([^\]]+)\](?!:)")
for rel, (fm, body) in concepts.items():
    ids = {s.get("id") for s in fm.get("sources", []) or [] if isinstance(s, dict)}
    for lab in set(FOOT.findall(body)):
        if lab not in ids:
            warnings.append(f"{rel}: fotnot [^{lab}] saknar sources-id")
    for _, t in LINK.findall(body):
        r = resolve(rel, t)
        if r is None: continue
        if r in concepts:
            edges.append((rel, r, "länk"))
        elif not r.endswith("/index.md") and not r.endswith(".csv") and not r.endswith(".jpg") and not r.endswith("/log.md"):
            warnings.append(f"{rel}: länk till {t} pekar inte på något begrepp (tillåtet, men kontrollera)")
    for s in fm.get("sources", []) or []:
        r = resolve(rel, s["resource"]) if "/" in s["resource"] and s["resource"].endswith(".md") else None
        if r and r in concepts:
            edges.append((rel, r, "källa"))
        elif r:
            warnings.append(f"{rel}: källa {s['resource']} finns inte i bundlen")

# ---------- index.md per katalog ----------
TITLES = {"": "WLM, Wandering Landscape Machine", "arkiv": "Arkivet: det som finns", "arkiv/maskiner": "Maskinen: namn och versioner",
          "arkiv/utstallningar": "Utställningar och visningar", "arkiv/platser": "Platser", "arkiv/personer": "Personer",
          "arkiv/dokument": "Dokument i arkivet", "arkiv/verk": "Verk", "arkiv/begrepp": "Begrepp",
          "dokumentation": "Forskningsdokumentation: löpande poster", "utflode": "Utflöden: artiklar, kapitel, katalogtexter, talmanus",
          "utflode/versioner": "Textversioner", "arbete": "Arbetet: luckor, bud, påståenden", "arbete/luckor": "Luckor",
          "arbete/bud": "Bud: Michaels svar på luckor", "arbete/pastaenden": "Påståenden", "arbete/anteckningar": "Anteckningar",
          "forankring": "Förankring: referenser", "agenter": "Lokala agenter", "_forslag": "Förslag från agenter (ej granskade)",
          "_forslag/bilder": "Bildförslag", "_forslag/underlag": "Underlag från agenter (ej granskade)",
          "_forslag/luckor": "Luckor som agenter föreslår", "bilder": "Bildfiler"}
DESC = {"arkiv": "maskiner, utställningar, platser, personer, dokument och begrepp, med sökvägar till H:\\wlm",
        "dokumentation": "daterade poster om vad som byggts, provats, ändrats och visats",
        "utflode": "texter som hämtar ur dokumentationen, versionerade",
        "arbete": "luckor, Michaels bud och påståendena texterna vilar på",
        "forankring": "litteratur och exempel som projektet vilar på",
        "agenter": "hur lokala agenter kan skriva utkast som Michael intygar"}
dirs = sorted({posixpath.dirname(r) for r in concepts} | {"/"})
alld = set()
for d in dirs:
    parts = d.strip("/").split("/") if d != "/" else []
    for i in range(len(parts) + 1):
        alld.add("/" + "/".join(parts[:i]) if i else "/")
for d in sorted(alld):
    key = d.strip("/")
    subs = sorted(x for x in alld if x != d and posixpath.dirname(x) == d)
    items = sorted((r, fm) for r, (fm, _) in concepts.items() if posixpath.dirname(r) == d)
    lines = []
    if d == "/":
        lines += ["---", 'okf_version: "0.3"', "title: WLM, Wandering Landscape Machine (OKF)",
                  "description: Kunskapsbank om Wandering Landscape Machine (WLM), Michael Johanssons och Andreas Siess pågående forsknings- och konstprojekt: maskinens versioner, platser, utställningar, forskningsdokumentationen och texterna som skrivs ur den.",
                  "license: LicenseRef-alla-rattigheter-forbehallna", "x-wlm-skapad: \"2026-12-12\"", "---", "",
                  "Läs först [AGENTS.md](AGENTS.md). Granskningslista: [GRANSKA.md](GRANSKA.md).", ""]
    if subs:
        lines += [f"# {TITLES.get(key, key)}", ""]
        for s in subs:
            k = s.strip("/")
            lines.append(f"* [{TITLES.get(k, k)}]({posixpath.basename(s)}/) - {DESC.get(k, '')}".rstrip(" -"))
        lines.append("")
    if items:
        lines += [f"# {TITLES.get(key, key)}" if not subs else "# Begrepp här", ""]
        for r, fm in items:
            lines.append(f"* [{fm.get('title', r)}]({posixpath.basename(r)}) - {fm.get('description', '')}")
        lines.append("")
    out = os.path.join(ROOT, key, "index.md")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, "w", encoding="utf-8", newline="\n").write("\n".join(lines))

if not os.path.exists(os.path.join(ROOT, "log.md")):
  open(os.path.join(ROOT, "log.md"), "w", encoding="utf-8", newline="\n").write("""# Logg

## 2026-12-12
* **Initialization**: Bundle för WLM skapad av Claude som parallell till Abadyl-bundlen, utan gemensamt innehåll. Inget är granskat av Michael ännu.
""")

open(os.path.join(ROOT, "AGENTS.md"), "w", encoding="utf-8", newline="\n").write("""# Till en LLM som läser den här bundlen

Det här är en OKF-bundle (Open Knowledge Format v0.3) om *Wandering Landscape Machine* (WLM), ett pågående forsknings- och konstprojekt
av Michael Johansson (Högskolan Kristianstad) och Andreas Siess. Projektets nuvarande maskin heter Umbra Machine.
Bundlen innehåller maskinens namn och versioner, platser, utställningar, personer, dokument, en löpande forskningsdokumentation och de texter
(artiklar, bokkapitel, katalogtexter, talmanus) som skrivs ur den, med versioner.

1. Börja i `index.md` och gå nedåt.
2. Fältet `x-wlm-register` säger vilken sorts kunskap ett begrepp är:
   * `dokumentation`: vad som finns och har hänt (dokument, utställningar, personer, dokumentationsposter).
   * `maskin`: maskinens namn, versioner och delar, fysiska och digitala. Håll isär versionerna; anta inte att ett namn betyder samma maskin.
   * `plats`: platser där maskinen byggts, visats eller som den arbetar med.
   * `metod`: tolkningar, påståenden i texterna, arbetsflöden.
   * `lucka`: en öppen fråga. Hitta inte på svar; säg att det är okänt.
3. Rapportera förtroendenivå (OKF §5.3) när du använder ett begrepp: overifierad, maskinbekräftad eller granskad av människa.
   Bara `human:michael-johansson` kan göra något granskat.
4. `x-wlm-pastaende` på påståenden skiljer `dokument` (belagt i arkivet), `minne` (Michaels uppgift) och `tolkning`.
5. `x-wlm-rost` säger vems röst ett påstående eller en text är: `michael`, `andreas` eller `gemensam`.
6. Skriv inte i bundlen utan att sätta `generated.by` till dig själv och `status: draft`.
7. Den här bundlen delar ingenting med Abadyl-bundlen. Blanda inte ihop dem.
""")

# ---------- GRANSKA.md ----------
rows = sorted((fm.get("x-wlm-register", ""), r, fm.get("title", r), tier(fm)) for r, (fm, _) in concepts.items())
g = ["# Granskningslista", "",
     "Rutorna här går inte att klicka i. Godkänn i stället i grafen (webbvyn på meguru, http://192.168.1.81:8091/): klicka på en nod, tryck Godkänn, och tryck sedan Kopiera godkännanden. Klistra in texten eller ladda upp filen godkannanden_wlm.txt i tråden, så lägger jag in `verified: {by: human:michael-johansson, at: ...}`. Du kan också skriva vilka du godkänner direkt i tråden.", ""]
cur = None
for reg, r, t, ti in rows:
    if reg != cur:
        g += ["", f"## {reg or 'övrigt'}", ""]; cur = reg
    g.append(f"- [ ] [{t}]({r.lstrip('/')}) ({ti})")
open(os.path.join(ROOT, "GRANSKA.md"), "w", encoding="utf-8", newline="\n").write("\n".join(g) + "\n")

# ---------- studio/ting_forslag.csv ----------
os.makedirs(os.path.join(ROOT, "studio"), exist_ok=True)
with open(os.path.join(ROOT, "studio", "ting_forslag.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f, delimiter=";")
    w.writerow(["titel", "tingtyp", "beskrivning", "relation", "mal", "okf_sokvag", "register", "fortroende"])
    for r, (fm, _) in sorted(concepts.items()):
        st = fm.get("x-wlm-studio-typ")
        if not st: continue
        rels = [(b, k) for a, b, k in edges if a == r and concepts[b][0].get("x-wlm-studio-typ")]
        if not rels:
            w.writerow([fm.get("title"), st, fm.get("description", ""), "", "", r, fm.get("x-wlm-register", ""), tier(fm)])
        seen = set()
        for b, k in rels:
            if b in seen: continue
            seen.add(b)
            bt = concepts[b][0]
            rel = "bygger_pa" if k == "källa" else ("ingar_i" if bt.get("type") == "Verk" and fm.get("type") in ("Stadsdel", "Röst") else "referens")
            w.writerow([fm.get("title"), st, fm.get("description", ""), rel, bt.get("title"), r, fm.get("x-wlm-register", ""), tier(fm)])

# ---------- rapport ----------
from collections import Counter
tiers = Counter(tier(fm) for fm, _ in concepts.values())
types = Counter(fm["type"] for fm, _ in concepts.values())
print("begrepp", len(concepts), "kanter", len(set((a, b) for a, b, _ in edges)))
print("typer", dict(types)); print("nivåer", dict(tiers))
print("varningar", len(warnings)); [print(" ", w_) for w_ in warnings]

# ---------- grafvy ----------
nodes = []
for r, (fm, body) in concepts.items():
    nodes.append({"id": r, "title": fm.get("title", r), "type": fm["type"], "reg": fm.get("x-wlm-register", ""),
                  "desc": fm.get("description", ""), "tier": tier(fm), "status": fm.get("status", "stable"),
                  "gen": str((fm.get("generated") or {}).get("by", "")), "body": body.strip(),
                  "img": (PREFIX + resolve(r, fm["resource"]).lstrip("/")) if fm["type"] == "Bild" and fm.get("resource") else None,
                  "at": str((fm.get("generated") or {}).get("at", "")), "sup": fm.get("superseded_by"),
                  "synl": fm.get("x-wlm-synlighet"), "ls": fm.get("x-wlm-lucka-status") or ("fylld" if fm.get("x-wlm-bud") else None), "tf": fm.get("x-wlm-taggforslag") or [], "tg": fm.get("x-wlm-taggar")})
links = sorted({(a, b, k) for a, b, k in edges})
data = json.dumps({"nodes": nodes, "links": [{"s": a, "t": b, "k": k} for a, b, k in links]}, ensure_ascii=False)
tpl = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "graf_mall.html"), encoding="utf-8").read()
open(HTML, "w", encoding="utf-8", newline="\n").write(tpl.replace("/*DATA*/null", data.replace("</", "<\\/")))
