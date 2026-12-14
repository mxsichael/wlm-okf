#!/usr/bin/env python3
"""Samlar en överblick över ett projekts material och agenternas arbete till status.json.

Återanvändbar mall: allt projektspecifikt ligger i en konfigurationsfil (projekt/<namn>.json).
Skriptet LÄSER bara. Det raderar, flyttar eller skriver aldrig något i arkiv, materialmappar eller bundle.
Det enda det skriver är i utdatamappen (status.json, historik.jsonl, utdrag/ med rapportutdrag).

Kör:  python -I -X utf8 insamla.py --konfig projekt/abadyl.json [--snabb]
  --snabb  hoppar över genomgången av materialmapparna och återanvänder senaste siffror
           (för täta uppdateringar av agentdelen; full genomgång t.ex. en gång per natt).
Bara Python-standardbiblioteket behövs.
"""
import argparse, datetime as dt, fnmatch, json, os, re, subprocess, sys, time
from pathlib import Path

KATEGORIER = {
    "bilder": "jpg jpeg png gif tif tiff bmp psd ai eps svg heic heif webp raw cr2 nef arw dng xcf tga pic pict pct iff sgi rgb exr hdr",
    "texter": "txt md doc docx rtf odt pdf pages wpd tex html htm xml csv xls xlsx ods key ppt pptx odp",
    "film": "mov mp4 avi mkv m4v mpg mpeg wmv flv swf fla dv mts 3gp webm",
    "ljud": "wav aif aiff mp3 m4a aac flac ogg wma mid midi sd2 au",
    "3d_och_cad": "obj fbx 3ds max blend dwg dxf skp c4d ma mb stl dae wrl vrml hrc scn dsc 6-0 lwo lws",
    "kod": "py js ts java c cpp h cs php lingo dir dcr cst pde ino sh ps1 json yml yaml css",
    "paket": "zip rar 7z gz tar sit sitx dmg iso",
}
EXT2KAT = {e: k for k, s in KATEGORIER.items() for e in s.split()}
SKRAP = {"thumbs.db", ".ds_store", "desktop.ini", "icon\r"}


def nu():
    return dt.datetime.now().astimezone()


def iso(ts):
    return dt.datetime.fromtimestamp(ts).astimezone().isoformat(timespec="seconds")


# ---------- material ----------

def rakna_rot(namn, sokvag, max_sek, hoppa_over=()):
    p = Path(sokvag)
    res = {"namn": namn, "sokvag": str(sokvag), "nabar": False}
    if not p.exists():
        res["fel"] = "inte nåbar just nu"
        return res
    start = time.time()
    kat = {k: {"antal": 0, "byte": 0} for k in list(KATEGORIER) + ["ovrigt"]}
    ext_r, under = {}, {}
    nyast, filer, mappar, avbruten = 0, 0, 0, False
    hoppa = {h.lower() for h in hoppa_over}
    stack = [(p, None)]
    while stack:
        if time.time() - start > max_sek:
            avbruten = True
            break
        d, topp = stack.pop()
        try:
            with os.scandir(d) as it:
                for e in it:
                    try:
                        if e.is_dir(follow_symlinks=False):
                            mappar += 1
                            if not e.name.startswith(("@", "#recycle", "$RECYCLE")) and e.name.lower() not in hoppa:
                                stack.append((e.path, topp or e.name))
                            continue
                        if e.name.lower() in SKRAP or e.name.startswith("._"):
                            continue
                        st = e.stat(follow_symlinks=False)
                    except OSError:
                        continue
                    ext = os.path.splitext(e.name)[1].lower().lstrip(".")
                    k = EXT2KAT.get(ext, "ovrigt")
                    kat[k]["antal"] += 1
                    kat[k]["byte"] += st.st_size
                    ext_r[ext or "(ingen)"] = ext_r.get(ext or "(ingen)", 0) + 1
                    t = topp or "(rot)"
                    u = under.setdefault(t, {"antal": 0, "byte": 0, "kat": {}})
                    u["antal"] += 1
                    u["byte"] += st.st_size
                    u["kat"][k] = u["kat"].get(k, 0) + 1
                    nyast = max(nyast, st.st_mtime)
                    filer += 1
        except OSError:
            continue
    res.update(
        nabar=True, filer=filer, mappar=mappar, kategorier=kat,
        byte=sum(v["byte"] for v in kat.values()),
        vanligaste_filtyper=sorted(ext_r.items(), key=lambda x: -x[1])[:15],
        undermappar=sorted(({"namn": n, **v} for n, v in under.items()), key=lambda x: -x["antal"])[:25],
        senast_andrad=iso(nyast) if nyast else None,
        sekunder=round(time.time() - start, 1), avbruten=avbruten,
    )
    return res


# ---------- agentrapporter ----------

def las_text(path):
    """Läser rapporter i UTF-8, UTF-16 (PowerShell-loggar) eller cp1252."""
    b = Path(path).read_bytes()
    if b[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return b.decode("utf-16", errors="replace")
    if len(b) > 3 and b[1:2] == b"\x00" and b[3:4] == b"\x00":
        return b.decode("utf-16-le", errors="replace")
    try:
        return b.decode("utf-8-sig")
    except UnicodeDecodeError:
        return b.decode("cp1252", errors="replace")


def utdrag(text, rader=10):
    ut = []
    for r in text.splitlines():
        s = r.strip()
        if not s or s.startswith(("|---", "<!--", "---")):
            continue
        if s.startswith(("#", "- ", "* ", "|")) or re.match(r"^\d", s) or ":" in s[:40]:
            ut.append(s[:220])
        if len(ut) >= rader:
            break
    return ut


def senaste_rapport(mapp, monster):
    if not mapp or not Path(mapp).exists():
        return None
    traffar = []
    try:
        for e in os.scandir(mapp):
            if e.is_file() and fnmatch.fnmatch(e.name.lower(), monster.lower()):
                traffar.append((e.stat().st_mtime, e.path))
    except OSError:
        return None
    if not traffar:
        return None
    traffar.sort()
    return traffar[-1][1], traffar[-1][0], len(traffar)


def git_senast(bundle, monster):
    try:
        ut = subprocess.run(["git", "-C", str(bundle), "log", "-n", "1", "--format=%ct|%an|%s",
                             "--grep", monster, "-F"], capture_output=True, text=True, timeout=30).stdout.strip()
    except Exception:
        return None
    if not ut:
        return None
    ts, an, s = ut.split("|", 2)
    return {"tid": iso(int(ts)), "av": an, "meddelande": s}


def agenter(konf, utmapp):
    rapportmapp = konf.get("rapportmapp")
    bundle = konf.get("okf", {}).get("bundle")
    utd = utmapp / "utdrag"
    utd.mkdir(exist_ok=True)
    lista = []
    for a in konf.get("agenter", []):
        rad = {k: a.get(k) for k in ("namn", "beskrivning", "schema", "var")}
        senast, rapport = None, None
        if a.get("rapport"):
            r = senaste_rapport(a.get("rapportmapp", rapportmapp), a["rapport"])
            if r:
                path, ts, antal = r
                senast = ts
                namn = Path(path).name
                rapport = {"fil": namn, "tid": iso(ts), "antal_rapporter": antal}
                if Path(path).suffix.lower() in (".md", ".txt", ".log"):
                    try:
                        text = las_text(path)
                        rapport["utdrag"] = utdrag(text, a.get("utdragsrader", 10))
                        (utd / (re.sub(r"[^\w.-]", "_", a["namn"]) + ".txt")).write_text(text[:200_000], encoding="utf-8")
                        rapport["helt"] = "utdrag/" + re.sub(r"[^\w.-]", "_", a["namn"]) + ".txt"
                    except OSError:
                        pass
        if a.get("git") and bundle:
            g = git_senast(bundle, a["git"])
            if g:
                rad["git"] = g
                t = dt.datetime.fromisoformat(g["tid"]).timestamp()
                senast = max(senast or 0, t)
        rad["rapport"] = rapport
        rad["senast"] = iso(senast) if senast else None
        if senast:
            timmar = (time.time() - senast) / 3600
            rad["timmar_sedan"] = round(timmar, 1)
            grans = a.get("forvantad_timmar", 26)
            rad["lage"] = "vid_behov" if grans is None else ("ok" if timmar <= grans else "sen")
        else:
            rad["lage"] = "okand"
        lista.append(rad)
    return lista


# ---------- OKF-bundle ----------

FM = re.compile(r"^---\s*\n(.*?)\n---", re.S)


def frontmatter(text):
    m = FM.match(text)
    if not m:
        return {}
    d = {}
    for r in m.group(1).splitlines():
        mm = re.match(r"^([\w-]+):\s*(.*)$", r)
        if mm:
            d[mm.group(1)] = mm.group(2).strip().strip('"').strip("'")
    return d


def okf(konf):
    o = konf.get("okf") or {}
    b = Path(o.get("bundle", ""))
    if not o or not (b / "index.md").exists():
        return None
    typer, luckor, fortkap = {}, {"oppna": 0, "fyllda": 0, "ersatta": 0}, {}
    oppna_lista = []
    forslag = {}
    for f in b.rglob("*.md"):
        rel = f.relative_to(b).as_posix()
        if rel.startswith(".") or "/." in rel or f.name in ("index.md", "log.md"):
            continue
        try:
            fm = frontmatter(f.read_text(encoding="utf-8", errors="replace")[:4000])
        except OSError:
            continue
        t = fm.get("type")
        if not t:
            continue
        typer[t] = typer.get(t, 0) + 1
        if rel.startswith("_forslag/"):
            del_ = rel.split("/")[1]
            forslag[del_] = forslag.get(del_, 0) + 1
        if t == o.get("lucktyp", "Lucka") and not rel.startswith("_forslag/"):
            if fm.get("status") == "deprecated":
                luckor["ersatta"] += 1
            elif fm.get("x-abadyl-lucka-status") == "fylld" or fm.get(o.get("fylld_nyckel", ""), "") == "fylld":
                luckor["fyllda"] += 1
            else:
                luckor["oppna"] += 1
                oppna_lista.append({"titel": fm.get("title", f.stem), "fil": rel})
    logg = []
    lf = b / "log.md"
    if lf.exists():
        datum = None
        for r in lf.read_text(encoding="utf-8", errors="replace").splitlines():
            if r.startswith("## "):
                datum = r[3:].strip()
            elif r.startswith("* ") and datum:
                txt = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", r[2:]).replace("**", "")
                logg.append({"datum": datum, "text": txt[:260]})
            if len(logg) >= o.get("loggrader", 25):
                break
    return {
        "begrepp": sum(typer.values()), "typer": sorted(typer.items(), key=lambda x: -x[1]),
        "luckor": luckor, "oppna_luckor": sorted(oppna_lista, key=lambda x: x["titel"])[:40],
        "forslag_att_granska": forslag, "logg": logg,
    }


# ---------- huvud ----------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--konfig", required=True)
    ap.add_argument("--snabb", action="store_true")
    ap.add_argument("--ut", help="ersätter utdatamapp i konfigurationen")
    arg = ap.parse_args()
    konf = json.loads(Path(arg.konfig).read_text(encoding="utf-8"))
    utmapp = Path(arg.ut or konf["utdatamapp"])
    utmapp.mkdir(parents=True, exist_ok=True)
    gammal = {}
    if (utmapp / "status.json").exists():
        try:
            gammal = json.loads((utmapp / "status.json").read_text(encoding="utf-8"))
        except ValueError:
            pass
    if arg.snabb and gammal.get("material"):
        material, material_tid = gammal["material"], gammal.get("material_tid")
    else:
        material = [rakna_rot(r["namn"], r["sokvag"], r.get("max_sekunder", 1800), r.get("hoppa_over", [])) for r in konf.get("material", [])]
        material_tid = nu().isoformat(timespec="seconds")
    status = {
        "projekt": konf.get("projekt"), "undertitel": konf.get("undertitel", ""),
        "uppdaterad": nu().isoformat(timespec="seconds"), "material_tid": material_tid,
        "material": material, "agenter": agenter(konf, utmapp), "okf": okf(konf),
        "lankar": konf.get("lankar", []), "kategorinamn": konf.get("kategorinamn", {}),
    }
    tmp = utmapp / "status.json.tmp"
    tmp.write_text(json.dumps(status, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, utmapp / "status.json")
    if not arg.snabb:
        snap = {"tid": status["uppdaterad"],
                "filer": {m["namn"]: m.get("filer") for m in material if m.get("nabar")},
                "kat": {k: sum(m["kategorier"][k]["antal"] for m in material if m.get("nabar"))
                        for k in list(KATEGORIER) + ["ovrigt"]}}
        if status["okf"]:
            snap["luckor"] = status["okf"]["luckor"]
            snap["begrepp"] = status["okf"]["begrepp"]
        with open(utmapp / "historik.jsonl", "a", encoding="utf-8") as h:
            h.write(json.dumps(snap, ensure_ascii=False) + "\n")
    print(f"Klart: {utmapp / 'status.json'}")


if __name__ == "__main__":
    sys.exit(main())
