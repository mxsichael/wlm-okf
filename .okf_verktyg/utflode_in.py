"""För in en ny version av en text (artikel, bokkapitel, katalogtext, talmanus) i WLM-bundlen, så att bundlen dokumenterar skrivprocessen.

  python -I utflode_in.py <bundle> <text.md> --kapitel umbra-machine-talmanus --version 2 \
      --av human:michael-johansson [--not "Omskrivet efter Kahubi-kommentarer"] [--datum 2026-12-10T09:00:00Z]

Vad som händer:
  * Texten sparas som ett eget begrepp: utflode/versioner/<text>-v<N>.md (type: Textversion),
    med hela texten i kroppen. Föregående version får status: deprecated och superseded_by -> den nya.
  * Markeringarna [källa: ...] och [LUCKA: ...] räknas. Jämfört med förra versionen listas
    nya och försvunna luckor och källor.
  * Nya luckor blir Lucka-begrepp (status: draft). En lucka som försvunnit ur texten märks
    x-wlm-forsvann-i: <version>, men räknas inte som besvarad förrän Michael säger det.
  * Textbegreppet (utflode/<text>.md) pekar på senaste versionen.
  * utflode/log.md får en rad per version: det är skrivprocessens dagbok.
"""
import argparse, datetime, json, os, re, unicodedata
import yaml

ap = argparse.ArgumentParser()
ap.add_argument("bundle"); ap.add_argument("fil")
ap.add_argument("--kapitel", required=True); ap.add_argument("--version", required=True)
ap.add_argument("--av", required=True, help="actor, t.ex. human:michael-johansson eller claude/opus-5.5")
ap.add_argument("--not", dest="anteckning", default=""); ap.add_argument("--titel", default=None)
ap.add_argument("--datum", default=datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
a = ap.parse_args()

B = a.bundle
KD = os.path.join(B, "utflode")
VD = os.path.join(KD, "versioner")
LD = os.path.join(B, "arbete", "luckor")
os.makedirs(VD, exist_ok=True); os.makedirs(LD, exist_ok=True)


def read(p):
    t = open(p, encoding="utf-8").read()
    if not t.startswith("---\n"):
        return {}, t, ""
    e = t.index("\n---\n", 4)
    return yaml.safe_load(t[4:e]) or {}, t[e + 5:], t[4:e]


def set_key(fm_txt, key, block):
    pat = re.compile(rf"(?m)^{re.escape(key)}:.*(?:\n[ -].*)*")
    return pat.sub(lambda m: block, fm_txt, count=1) if pat.search(fm_txt) else fm_txt + "\n" + block


def norm(s):
    s = unicodedata.normalize("NFKC", s).lower()
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", "", s)).strip()


def slug(s):
    s = norm(s)
    for x, y in (("å", "a"), ("ä", "a"), ("ö", "o")):
        s = s.replace(x, y)
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:50] or "lucka"


_, text, _ = read(a.fil)
fm_src, _, _ = read(a.fil)
titel = a.titel or fm_src.get("title") or a.kapitel
luckor = [x.strip() for x in re.findall(r"\[LUCKA:([^\]]*)\]", text) if x.strip()]
kallor = [x.strip() for x in re.findall(r"\[källa:([^\]]*)\]", text) if x.strip()]
ord_ = len(re.findall(r"\w+", re.sub(r"\[[^\]]*\]", "", text)))

# förra versionen
prev = None
for f in sorted(os.listdir(VD)):
    if f.startswith(a.kapitel + "-v") and f.endswith(".md"):
        fm, _, _ = read(os.path.join(VD, f))
        if fm.get("status") != "deprecated":
            prev = (f, fm)
pl = set(prev[1].get("x-wlm-luckor", [])) if prev else set()
pk = set(prev[1].get("x-wlm-kallor", [])) if prev else set()
nl, nk = set(map(norm, luckor)), set(map(norm, kallor))

# luckor -> begrepp
befintliga = {}
for f in os.listdir(LD):
    if f.endswith(".md") and f not in ("index.md", "log.md"):
        fm, _, _ = read(os.path.join(LD, f))
        for q in [fm.get("description", ""), fm.get("x-wlm-lucktext", "")]:
            if q: befintliga[norm(q)] = f
vnamn = f"{a.kapitel}-v{a.version}.md"
lucklankar = []
for q in luckor:
    f = befintliga.get(norm(q))
    if not f:
        f = f"{a.kapitel}-{slug(q)}.md"
        if not os.path.exists(os.path.join(LD, f)):
            open(os.path.join(LD, f), "w", encoding="utf-8", newline="\n").write(f"""---
type: Lucka
title: {json.dumps(q[:80], ensure_ascii=False)}
description: {json.dumps(q, ensure_ascii=False)}
status: draft
tags: [lucka]
generated: {{by: {json.dumps(a.av)}, at: {json.dumps(a.datum)}}}
x-wlm-register: lucka
x-wlm-lucktext: {json.dumps(q, ensure_ascii=False)}
x-wlm-uppstod-i: {json.dumps(vnamn)}
---

# Fråga
{q}

# Uppstod i
[{titel}, version {a.version}](../../utflode/versioner/{vnamn})

# Svar
*Inte besvarat.*
""")
        befintliga[norm(q)] = f
    lucklankar.append(f"* [{q}](../../arbete/luckor/{f})")
for q in sorted(pl - nl):
    f = befintliga.get(q)
    if f:
        p = os.path.join(LD, f); fm, body, ft = read(p)
        if not fm.get("x-wlm-forsvann-i"):
            ft = set_key(ft, "x-wlm-forsvann-i", f"x-wlm-forsvann-i: {json.dumps(vnamn)}")
            open(p, "w", encoding="utf-8", newline="\n").write("---\n" + ft + "\n---\n" + body)

def diff(ny, gammal, rubrik):
    add, rem = sorted(ny - gammal), sorted(gammal - ny)
    out = []
    if add: out.append(f"**Nya {rubrik}:** " + "; ".join(add))
    if rem: out.append(f"**Borta sedan förra versionen:** " + "; ".join(rem))
    return out

forandr = (diff(nl, pl, "luckor") + diff(nk, pk, "källor")) if prev else ["Första versionen i bundlen."]
prevlank = f"[version {prev[1].get('x-wlm-version')}]({prev[0]})" if prev else "ingen"
body = f"""# Om versionen
{a.anteckning}

Text: [{titel}](../{a.kapitel}.md). Föregående: {prevlank}. Ord: {ord_}. Luckor: {len(luckor)}. Källmarkeringar: {len(kallor)}.

# Förändring
""" + ("\n".join(f"* {x}" for x in forandr)) + """

# Luckor i denna version
""" + ("\n".join(lucklankar) or "inga") + """

# Text
""" + re.sub(r"(?m)^#", "##", text.strip()) + "\n"

fmv = {
    "type": "Textversion", "title": f"{titel}, version {a.version}",
    "description": f"Version {a.version} av {titel} ({a.datum[:10]}), {ord_} ord, {len(luckor)} luckor.",
    "status": "stable", "generated": {"by": a.av, "at": a.datum},
    "x-wlm-register": "metod", "x-wlm-text": a.kapitel, "x-wlm-version": str(a.version),
    "x-wlm-ord": ord_, "x-wlm-luckor": sorted(nl), "x-wlm-kallor": sorted(nk),
    "x-wlm-kallfil": os.path.basename(a.fil),
}
if a.av.startswith("human:"):
    fmv["verified"] = [{"by": a.av, "at": a.datum}]
open(os.path.join(VD, vnamn), "w", encoding="utf-8", newline="\n").write(
    "---\n" + yaml.safe_dump(fmv, allow_unicode=True, sort_keys=False, width=1000) + "---\n\n" + body)

if prev:
    p = os.path.join(VD, prev[0]); fm, b, ft = read(p)
    ft = set_key(ft, "status", "status: deprecated")
    ft = set_key(ft, "superseded_by", f"superseded_by: {vnamn}")
    open(p, "w", encoding="utf-8", newline="\n").write("---\n" + ft + "\n---\n" + b)

# textbegreppet pekar på senaste versionen
kp = os.path.join(KD, f"{a.kapitel}.md")
if os.path.exists(kp):
    fm, b, ft = read(kp)
    b = re.sub(r"\n# Senaste version\n.*?(?=\n# |\Z)", "", b, flags=re.S)
    b = b.rstrip() + f"\n\n# Senaste version\n[Version {a.version}, {a.datum[:10]}](versioner/{vnamn}). Hela historiken i [versioner](versioner/) och i [skrivloggen](log.md).\n"
    open(kp, "w", encoding="utf-8", newline="\n").write("---\n" + ft + "\n---\n" + b)

# skrivprocessens dagbok (datumrubriker, nyast först)
lp = os.path.join(KD, "log.md")
old = open(lp, encoding="utf-8").read() if os.path.exists(lp) else "# Skrivprocessen\n"
dag = a.datum[:10]
rad = f"* **{'Creation' if not prev else 'Update'}**: [{titel}, version {a.version}](versioner/{vnamn}) av `{a.av}`. " + \
      (a.anteckning + " " if a.anteckning else "") + " ".join(forandr)
sek = {}
for blk in re.split(r"(?m)^## ", old)[1:]:
    d, _, rest = blk.partition("\n")
    sek.setdefault(d.strip(), []).extend(l for l in rest.strip().split("\n") if l.strip())
sek.setdefault(dag, []).insert(0, rad)
open(lp, "w", encoding="utf-8", newline="\n").write("# Skrivprocessen\n\n" + "\n\n".join(f"## {d}\n" + "\n".join(sek[d]) for d in sorted(sek, reverse=True)) + "\n")
print(f"{vnamn}: {ord_} ord, {len(luckor)} luckor, {len(kallor)} källor. " + " ".join(forandr))
