"""Bildagent för WLM-bundlen (OKF v0.3).

Hittar nya bilder i arkivet, gör en liten webbkopia, ber en lokal bildmodell (Ollama) beskriva bilden
och välja taggar ur bundlens egen vokabulär, och skriver ett FÖRSLAG till begrepp av typen Bild.

Regler:
  * Läser arkivet, skriver aldrig i det. Allt skrivs i bundlen (under _forslag/ och bilder/) och i rapportmappen.
  * Varje begrepp får status: draft och generated.by: <maskin>/<modell>. Michael väljer sedan i grafen:
    visas, bara referens eller bort. Först då blir begreppet granskat.

Kör:  python -I bildagent.py --config bildagent.json
      python -I bildagent.py --config bildagent.json --torrkorning   (ingen modell, bara inventering)
"""
import argparse, base64, datetime, hashlib, io, json, os, re, sqlite3, sys, urllib.request

BILDTYPER = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".gif", ".bmp", ".webp"}


def nu():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def slug(s):
    s = s.lower()
    for a, b in (("å", "a"), ("ä", "a"), ("ö", "o"), ("é", "e"), ("ü", "u")):
        s = s.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:60] or "bild"


def las_fm(p):
    t = open(p, encoding="utf-8").read()
    if not t.startswith("---\n"):
        return None
    import yaml
    return yaml.safe_load(t[4:t.index("\n---\n", 4)])


def vokabular(bundle):
    """Taggar = titlar på verk, stadsdelar, utställningar, röster och begrepp i bundlen, plus deras sökväg."""
    v = {}
    for d, _, fs in os.walk(bundle):
        if os.sep + "_forslag" in d:
            continue
        for f in fs:
            if f.endswith(".md") and f not in ("index.md", "log.md"):
                p = os.path.join(d, f)
                fm = las_fm(p)
                if fm and fm.get("type") in ("Verk", "Stadsdel", "Utställning", "Röst", "Begrepp", "Nätverk"):
                    rel = "/" + os.path.relpath(p, bundle).replace(os.sep, "/")
                    v[fm.get("title", f)] = rel
    return v


def tumnagel(p, maxsida):
    from PIL import Image
    im = Image.open(p)
    im.seek(0)
    im = im.convert("RGB")
    im.thumbnail((maxsida, maxsida))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=82)
    return buf.getvalue(), im.size


def exif_datum(p):
    try:
        from PIL import Image
        ex = Image.open(p).getexif()
        d = ex.get(36867) or ex.get(306)
        if d:
            return d[:10].replace(":", "-")
    except Exception:
        pass
    return None


def fraga_modell(cfg, jpg, sokvag, vok):
    lista = "\n".join(f"- {t}" for t in sorted(vok))
    prompt = f"""Du hjälper konstnären Michael Johansson att katalogisera arkivet till forsknings- och konstprojektet Wandering Landscape Machine (WLM), som han gör tillsammans med Andreas Siess:
maskiner av ljus, skuggor, kamera och ljud, i fysiska och digitala versioner. Bilden ligger i arkivet som: {sokvag}

Svara på svenska, sakligt. Hitta inte på namn, platser eller årtal som inte syns i bilden eller sökvägen.
1. beskrivning: 1–3 meningar om vad bilden faktiskt visar.
2. taggar: välj ENDAST ur listan nedan de som bilden tydligt visar eller hör till. Tom lista om inget passar.
3. sakerhet: hog, medel eller lag.
4. motivering: en mening om varför taggarna valts (t.ex. sökvägen, synliga föremål).

Taggar:
{lista}"""
    schema = {"type": "object", "properties": {
        "beskrivning": {"type": "string"}, "taggar": {"type": "array", "items": {"type": "string"}},
        "sakerhet": {"type": "string", "enum": ["hog", "medel", "lag"]}, "motivering": {"type": "string"}},
        "required": ["beskrivning", "taggar", "sakerhet", "motivering"]}
    body = {"model": cfg["modell"], "stream": False, "format": schema, "think": False,
            "options": {"temperature": 0.2},
            "messages": [{"role": "user", "content": prompt, "images": [base64.b64encode(jpg).decode()]}]}
    req = urllib.request.Request(cfg.get("ollama", "http://127.0.0.1:11434") + "/api/chat",
                                 data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        svar = json.loads(json.loads(r.read())["message"]["content"])
    svar["taggar"] = [t for t in svar.get("taggar", []) if t in vok]  # bara känd vokabulär
    return svar


def modellen_ser(cfg):
    req = urllib.request.Request(cfg.get("ollama", "http://127.0.0.1:11434") + "/api/show",
                                 data=json.dumps({"model": cfg["modell"]}).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return "vision" in json.loads(r.read()).get("capabilities", [])


def yaml_str(s):
    return json.dumps(s, ensure_ascii=False)


def skriv_begrepp(bundle, sha, src, rel_tumme, svar, vok, cfg, storlek, datum, kopior=()):
    andra = [k for k in kopior if k != src]
    kopior_txt = ("\n\nSamma bild finns också på:\n" + "\n".join(f"* `{k}`" for k in andra)) if andra else ""
    namn = os.path.basename(src)
    fil = os.path.join(bundle, "_forslag", "bilder", f"{slug(os.path.splitext(namn)[0])}-{sha[:8]}.md")
    os.makedirs(os.path.dirname(fil), exist_ok=True)
    taggar = svar.get("taggar", []) if svar else []
    lankar = " · ".join(f"[{t}](../..{vok[t]})" for t in taggar) or "inga"
    fm = [
        "---", "type: Bild", f"title: {yaml_str(namn)}",
        f"description: {yaml_str((svar or {}).get('beskrivning', 'Ej beskriven ännu (torrkörning).').split('.')[0][:160])}",
        f"resource: {yaml_str('../../' + rel_tumme)}", "status: draft",
        f"generated: {{by: {yaml_str(cfg['maskin'] + '/' + (cfg['modell'] if svar else 'inventering'))}, at: {yaml_str(nu())}}}",
        "sources:", f"  - {{id: original, resource: {yaml_str('arkivfil: ' + src)}, title: Originalbild i arkivet}}",
        "x-wlm-register: dokumentation", "x-wlm-synlighet: forslag",
        f"x-wlm-arkivsokvag: {yaml_str(src)}", f"x-wlm-sha256: {sha}",
        f"x-wlm-kopior: {len(andra)}",
        f"x-wlm-taggforslag: {json.dumps(taggar, ensure_ascii=False)}",
        f"x-wlm-sakerhet: {(svar or {}).get('sakerhet', 'okand')}",
    ]
    if datum:
        fm.append(f"x-wlm-exifdatum: \"{datum}\"")
    fm.append("---")
    body = f"""
![{namn}](../../{rel_tumme})

# Vad bilden visar
{(svar or {}).get('beskrivning', '*Inte beskriven ännu.*')}[^original]

# Föreslagna taggar
{lankar}

{('Motivering: ' + svar['motivering']) if svar and svar.get('motivering') else ''}

# Fil
Webbkopia {storlek[0]}×{storlek[1]} px. Arkivsökväg: `{src}`{kopior_txt}

[^original]: {src}
"""
    open(fil, "w", encoding="utf-8", newline="\n").write("\n".join(fm) + "\n" + body)
    return fil


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--torrkorning", action="store_true")
    a = ap.parse_args()
    cfg = json.load(open(a.config, encoding="utf-8"))
    bundle, rapporter = cfg["bundle"], cfg["rapporter"]
    for arkiv in cfg["arkivrotter"]:
        for ut in (bundle, rapporter):
            if os.path.abspath(ut).lower().startswith(os.path.abspath(arkiv).lower()):
                sys.exit(f"Vägrar: {ut} ligger inne i arkivet {arkiv}")
    vok = vokabular(bundle)
    if not a.torrkorning and not modellen_ser(cfg):
        sys.exit(f"Modellen {cfg['modell']} saknar bildförmåga enligt Ollama. Byt modell i {a.config}.")
    db = sqlite3.connect(cfg["tillstand"])
    db.execute("create table if not exists bild(sha text primary key, sokvag text, begrepp text, tid text)")
    db.execute("create table if not exists fil(sokvag text primary key, storlek int, mtime real, sha text)")
    gjort, hoppade, fel = [], 0, []
    filt = [f.lower() for f in cfg.get("sokvagsfilter", [])]
    grupper = {}
    for rot in cfg["arkivrotter"]:
        for d, dirs, fs in os.walk(rot):
            dirs[:] = [x for x in dirs if not x.startswith((".", "@", "#"))]
            for f in fs:
                if os.path.splitext(f)[1].lower() not in BILDTYPER:
                    continue
                p = os.path.join(d, f)
                try:
                    st = os.stat(p)
                    if st.st_size < cfg.get("min_bytes", 20000):
                        continue
                    rad = db.execute("select storlek, mtime, sha from fil where sokvag=?", (p,)).fetchone()
                    if rad and rad[0] == st.st_size and rad[1] == st.st_mtime:
                        sha = rad[2]
                    else:
                        sha = sha256(p)
                        db.execute("insert or replace into fil values (?,?,?,?)", (p, st.st_size, st.st_mtime, sha))
                    grupper.setdefault(sha, []).append(p)
                except Exception as e:
                    fel.append(f"{p}: {e}")
    db.commit()
    # ordning: grupper där någon sökväg matchar filtret först
    def prio(item):
        return 0 if any(x in p.lower() for p in item[1] for x in filt) else 1
    for sha, vagar in sorted(grupper.items(), key=prio):
        if len(gjort) >= cfg.get("max_per_korning", 50):
            break
        if filt and cfg.get("bara_filter", True) and prio((sha, vagar)):
            continue
        if db.execute("select 1 from bild where sha=?", (sha,)).fetchone():
            hoppade += 1
            continue
        vagar.sort(key=lambda p: (0 if any(x in p.lower() for x in filt) else 1, len(p)))
        p = vagar[0]
        try:
            jpg, storlek = tumnagel(p, cfg.get("webbstorlek", 1200))
            rel = f"bilder/{sha[:2]}/{sha[:16]}.jpg"
            os.makedirs(os.path.join(bundle, os.path.dirname(rel)), exist_ok=True)
            open(os.path.join(bundle, rel), "wb").write(jpg)
            svar = None if a.torrkorning else fraga_modell(cfg, tumnagel(p, 896)[0], p, vok)
            fil = skriv_begrepp(bundle, sha, p, rel, svar, vok, cfg, storlek, exif_datum(p), vagar)
            if not a.torrkorning:
                db.execute("insert into bild values (?,?,?,?)", (sha, p, fil, nu()))
            db.commit()
            gjort.append((p, svar))
        except Exception as e:
            fel.append(f"{p}: {e}")
    dag = datetime.date.today().isoformat()
    os.makedirs(rapporter, exist_ok=True)
    rp = os.path.join(rapporter, f"bildagent_{dag}.md")
    with open(rp, "a", encoding="utf-8") as r:
        r.write(f"# Bildagent {nu()}\n\nModell: {cfg['modell'] if not a.torrkorning else 'torrkörning'}. "
                f"Nya förslag: {len(gjort)}. Redan kända (hoppade): {hoppade}. Fel: {len(fel)}.\n\n")
        for p, s in gjort:
            r.write(f"- `{p}`: {', '.join(s['taggar']) if s and s.get('taggar') else '(inga taggar)'}\n")
        for e in fel:
            r.write(f"- FEL {e}\n")
        r.write("\n")
    print(f"{len(gjort)} nya, {hoppade} kända, {len(fel)} fel. Rapport: {rp}")


if __name__ == "__main__":
    main()
