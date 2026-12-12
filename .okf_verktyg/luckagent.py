"""Luckagenten: gemensam kärna för arkivdelen (yurakucho) och webbdelen (molnet).

Principen (Michael 2026-12-10): luckor är något Michael ombeds fylla i. Agenter lägger bara fram UNDERLAG
med källor, aldrig svar, och föreslår nya luckor ur Michaels bud. Allt agenter skriver är status: draft
i _forslag/ tills Michael godkänner eller väljer bort det i redigeringsläget. Agenter ändrar aldrig
Michaels egna begrepp (luckor, bud, dokumentation, utflöden).

  python -I luckagent.py lista --bundle <b> --kalla arkiv|webb [--max 5]       -> JSON med uppgifter på stdout
  python -I luckagent.py skriv --bundle <b> --kalla arkiv|webb --av <aktör> --in svar.json

svar.json är en lista med poster:
  {"typ": "underlag", "lucka": "/arbete/luckor/x.md", "sammanfattning": "...", "sakerhet": "lag|medel|hog",
   "fynd": [{"text": "...", "kalla": {"titel": "...", "url": "https://..." | "arkivsokvag": "...", "datum": "..."}}]}  (eller "kallor": [..] för samma fynd i flera källor)
  {"typ": "inget", "lucka": "/arbete/luckor/x.md", "kommentar": "vad som söktes och varför inget hittades"}
  {"typ": "foljd", "bud": "/arbete/bud/y.md", "luckor": [{"titel": "...", "fraga": "...", "motivering": "..."}]}
"""
import argparse, datetime, json, os, re, sys

import yaml

LAS_TYPER = ("Lucka", "Bud")


def nu():
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def js(s):
    return json.dumps(s, ensure_ascii=False)


def slug(s):
    s = s.lower()
    for a, b in (("å", "a"), ("ä", "a"), ("ö", "o"), ("é", "e"), ("ü", "u")):
        s = s.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:60] or "x"


def las(p):
    t = open(p, encoding="utf-8").read()
    if not t.startswith("---\n"):
        return None, t
    e = t.index("\n---\n", 4)
    try:
        return yaml.safe_load(t[4:e]) or {}, t[e + 5:]
    except yaml.YAMLError:
        return None, t


def alla(bundle):
    ut = {}
    for d, ds, fs in os.walk(bundle):
        ds[:] = [x for x in ds if not x.startswith(".")]
        for f in fs:
            if f.endswith(".md") and f not in ("index.md", "log.md", "AGENTS.md", "GRANSKA.md"):
                p = os.path.join(d, f)
                fm, body = las(p)
                if fm and fm.get("type"):
                    ut["/" + os.path.relpath(p, bundle).replace(os.sep, "/")] = (fm, body)
    return ut


def abs_ref(fran, ref):
    return os.path.normpath(os.path.join(os.path.dirname(fran), ref)).replace(os.sep, "/")


def rel(fran, till):
    return os.path.relpath(till, os.path.dirname(fran)).replace(os.sep, "/")


def lista(a):
    B = alla(a.bundle)
    har = set()      # luckor som redan har underlag (eller "inget") från denna källa
    behandlade = set()  # bud som redan fått följdförslag
    for r, (fm, _) in B.items():
        if fm.get("type") == "Underlag" and fm.get("x-wlm-kalla") == a.kalla and fm.get("x-wlm-for-lucka"):
            har.add(abs_ref(r, fm["x-wlm-for-lucka"]))
        if fm.get("type") == "Lucka" and fm.get("x-wlm-foreslagen-ur"):
            behandlade.add(abs_ref(r, fm["x-wlm-foreslagen-ur"]))
    mark = os.path.join(a.bundle, "_forslag", "luckor", ".behandlade_bud.txt")
    if os.path.exists(mark):
        behandlade |= {l.strip() for l in open(mark, encoding="utf-8") if l.strip()}
    upp = []
    for r, (fm, body) in sorted(B.items(), key=lambda x: str((x[1][0].get("generated") or {}).get("at", "")), reverse=True):
        if fm.get("type") != "Lucka" or fm.get("status") == "deprecated" or r in har or (r.startswith("/_forslag/") and fm.get("status") == "draft"):
            continue
        if (fm.get("x-wlm-lucka-status") or ("fylld" if fm.get("x-wlm-bud") else "oppen")) == "fylld":
            continue
        ctx = ""
        for k in ("x-wlm-uppstod-i", "x-wlm-foljer-av"):
            if fm.get(k):
                q = abs_ref(r, fm[k])
                if q not in B:  # bart filnamn: leta upp filen var den än ligger i bundlen
                    namn = "/" + str(fm[k]).replace("\\", "/").split("/")[-1]
                    q = next((x for x in B if x.endswith(namn)), q)
                if q in B:
                    ctx += f"{B[q][0].get('title')}: {B[q][0].get('description', '')}\n"
        fraga = fm.get("x-wlm-lucktext")
        if not fraga:  # utan lucktext: titeln är frågan, beskrivningen är sammanhang
            fraga = fm.get("title") or fm.get("description")
            if fm.get("description") and fm.get("description") != fraga:
                ctx += f"Anteckning: {fm.get('description')}\n"
        upp.append({"typ": "underlag", "lucka": r, "titel": fm.get("title"), "fraga": fraga,
                    "sammanhang": ctx.strip(), "granskad_av_michael": any(str(v.get("by", "")).startswith("human:") for v in (fm.get("verified") or []) if isinstance(v, dict))})
    # Michaels luckor (granskade) först, sedan nyast
    upp.sort(key=lambda u: not u["granskad_av_michael"])
    upp = upp[: a.max]
    if a.kalla == "webb":  # följdluckor ur Michaels bud föreslås av webbdelen (större modell)
        for r, (fm, body) in sorted(B.items()):
            if fm.get("type") == "Bud" and r not in behandlade and fm.get("status") != "deprecated":
                lucka = abs_ref(r, fm["x-wlm-fyller"]) if fm.get("x-wlm-fyller") else None
                upp.append({"typ": "foljd", "bud": r, "budtext": re.sub(r"\[\^[^\]]+\]", "", body.split("\n# ")[0]).strip(),
                            "lucka": lucka, "luckans_fraga": (B.get(lucka, ({}, ""))[0].get("x-wlm-lucktext") if lucka else None),
                            "befintliga_luckor": sorted({fm2.get("title") for fm2, _ in B.values() if fm2.get("type") == "Lucka"})[:200]})
    json.dump(upp, sys.stdout, ensure_ascii=False, indent=1)


def skriv_fil(p, fm_rader, body):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8", newline="\n").write("---\n" + "\n".join(fm_rader) + "\n---\n" + body)


def ledig(p):
    b, i = p[:-3], 2
    while os.path.exists(p):
        p = f"{b}-{i}.md"; i += 1
    return p


def skriv(a):
    B = alla(a.bundle)
    svar = json.load(open(a.__dict__["in"], encoding="utf-8"))
    at, logg, gjorda_bud = nu(), [], []
    for s in svar:
        if s.get("typ") in ("underlag", "inget"):
            lr = s["lucka"]
            if lr not in B:
                print("hoppar över, luckan finns inte:", lr); continue
            lfm = B[lr][0]
            p = ledig(os.path.join(a.bundle, "_forslag", "underlag", f"{a.kalla}-{slug(lfm.get('title', ''))[:50]}.md"))
            lp = os.path.join(a.bundle, lr.lstrip("/"))
            fynd = s.get("fynd") or []
            src, rader = [], []
            for f in fynd:
                refs = ""
                for k in (f.get("kallor") or [f.get("kalla") or {}]):
                    res = k.get("url") or ("arkivfil: " + k["arkivsokvag"] if k.get("arkivsokvag") else "okänd källa")
                    i = len(src) + 1
                    src.append({"id": f"k{i}", "resource": res, "title": k.get("titel", res)[:200], **({"last_modified": str(k["datum"])} if k.get("datum") else {})})
                    refs += f"[^k{i}]"
                rader.append(f"* {f.get('text', '').strip()}{refs}")
            inget = s["typ"] == "inget" or not fynd
            fm = ["type: Underlag", "title: " + js(("Inget hittat" if inget else "Underlag") + f" ({a.kalla}): " + lfm.get("title", "")[:70]),
                  "description: " + js((s.get("kommentar") if inget else s.get("sammanfattning", "")).strip()[:200] or "–"),
                  "status: draft", f"generated: {{by: {js(a.av)}, at: {js(at)}}}", "x-wlm-register: metod",
                  f"x-wlm-kalla: {a.kalla}", "x-wlm-for-lucka: " + js(rel(p, lp)),
                  f"x-wlm-sakerhet: {s.get('sakerhet', 'lag') if not inget else 'ingen'}"]
            if src:
                fm.append("sources:\n" + "\n".join("  - " + js(x) for x in src))
            body = (f"\n# Till luckan\n[{lfm.get('title')}]({rel(p, lp)})\n\n"
                    + ("# Vad som söktes\n" + (s.get("kommentar") or "") + "\n" if inget else
                       f"# Sammanfattning\n{s.get('sammanfattning', '').strip()}\n\n# Fynd\n" + "\n".join(rader) + "\n")
                    + "\n*Underlag, inte svar. Luckan fyller Michael själv.*\n"
                    + ("\n" + "\n".join(f"[^{x['id']}]: {x['title']}, {x['resource']}" for x in src) + "\n" if src else ""))
            skriv_fil(p, fm, body)
            r = "/" + os.path.relpath(p, a.bundle).replace(os.sep, "/")
            logg.append(f"* **Creation**: {'Inget hittat' if inget else 'Underlag'} ({a.kalla}) till luckan [{lfm.get('title')}]({lr.lstrip('/')}): [förslag]({r.lstrip('/')}).")
        elif s.get("typ") == "foljd":
            br = s["bud"]
            if br not in B:
                print("hoppar över, budet finns inte:", br); continue
            bp = os.path.join(a.bundle, br.lstrip("/"))
            for l in s.get("luckor") or []:
                p = ledig(os.path.join(a.bundle, "_forslag", "luckor", slug(l["titel"]) + ".md"))
                fm = ["type: Lucka", "title: " + js(l["titel"].strip()[:120]), "description: " + js(l.get("fraga", l["titel"]).strip()[:200]),
                      "status: draft", "tags: [lucka]", f"generated: {{by: {js(a.av)}, at: {js(at)}}}", "x-wlm-register: lucka",
                      "x-wlm-lucka-status: oppen", "x-wlm-lucktext: " + js(l.get("fraga", l["titel"]).strip()),
                      "x-wlm-foljer-av: " + js(rel(p, bp)), "x-wlm-foreslagen-ur: " + js(rel(p, bp))]
                body = (f"\n# Fråga\n{l.get('fraga', l['titel']).strip()}\n\n# Följer av\n[{B[br][0].get('title')}]({rel(p, bp)})\n\n"
                        f"# Varför\n{l.get('motivering', '').strip()}\n\n*Föreslagen av {a.av}. Godkänn för att göra den till en lucka, eller välj Inte relevant.*\n\n# Svar\n*Inte besvarat.*\n")
                skriv_fil(p, fm, body)
                r = "/" + os.path.relpath(p, a.bundle).replace(os.sep, "/")
                logg.append(f"* **Creation**: Föreslagen följdlucka [{l['titel']}]({r.lstrip('/')}) ur [{B[br][0].get('title')}]({br.lstrip('/')}).")
            gjorda_bud.append(br)
    if gjorda_bud:
        mark = os.path.join(a.bundle, "_forslag", "luckor", ".behandlade_bud.txt")
        os.makedirs(os.path.dirname(mark), exist_ok=True)
        with open(mark, "a", encoding="utf-8") as f:
            f.write("".join(b + "\n" for b in gjorda_bud))
    if logg:
        lp = os.path.join(a.bundle, "log.md")
        old = open(lp, encoding="utf-8").read() if os.path.exists(lp) else "# Logg\n"
        dag = at[:10]
        head, _, tail = old.partition("\n\n")
        if tail.startswith(f"## {dag}\n"):
            tail = tail[len(f"## {dag}\n"):]
        open(lp, "w", encoding="utf-8", newline="\n").write(f"{head}\n\n## {dag}\n" + "\n".join(logg) + "\n" + tail)
    print(len(logg), "förslag skrivna")


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    l = sp.add_parser("lista"); l.add_argument("--bundle", required=True); l.add_argument("--kalla", choices=["arkiv", "webb"], required=True); l.add_argument("--max", type=int, default=5)
    s = sp.add_parser("skriv"); s.add_argument("--bundle", required=True); s.add_argument("--kalla", choices=["arkiv", "webb"], required=True); s.add_argument("--av", required=True); s.add_argument("--in", required=True)
    a = ap.parse_args()
    a.bundle = os.path.abspath(a.bundle)
    lista(a) if a.cmd == "lista" else skriv(a)


if __name__ == "__main__":
    main()
