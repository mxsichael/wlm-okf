"""Synk mellan bundlen (källan) och Notion-databasen "WLM OKF" (spegel + arbetsfält tillbaka).

Själva Notion-anropen görs av Claude i molnet (Notion nås bara därifrån). Det här skriptet gör allt annat:

  python3 -I notion_synk.py ut --bundle . [--max-text 1200]
      -> JSON på stdout: {"skapa": [...], "uppdatera": [...], "ta_bort": [...], "lankar": {...}}
         Varje post: sokvag, hash, egenskaper (Notion-namn -> värde), text (sidans innehåll),
         lankar (sökvägar begreppet pekar på) och inlankar (sökvägar som pekar på begreppet).
         Bara begrepp som är nya eller ändrade sedan förra synken (enligt .okf_verktyg/notion_state.json).
  python3 -I notion_synk.py spara --bundle . --in ids.json
      ids.json: [{"sokvag": "/x.md", "page": "<notion-sid-id>", "hash": "..."}] -> uppdaterar tillståndet.
  python3 -I notion_synk.py in --bundle . --in rader.json
      rader.json: rader ur Notion där arbetsfälten är ifyllda:
      [{"sokvag": "/x.md", "godkann": true, "inte_relevant": false, "bildval": "visas", "kommentar": "...",
        "bud": "...", "budslag": "minne", "nya_luckor": "..."}]
      Utför dem som Michaels ändringar (samma funktioner som redigeringsläget), skriver log.md,
      och skriver på stdout: [{"sokvag": ..., "meddelande": "..."}] att visa i fältet Synkmeddelande.

Konfliktregel: Godkänn, Inte relevant och Bildval gäller den version Michael såg i Notion. Om begreppet har
ändrats i grafen efter förra speglingen förs de inte in; meddelandet ber honom titta igen. Kommentarer,
bud och nya luckor förs alltid in, eftersom de lägger till och inte skriver över.
"""
import argparse, hashlib, json, os, re, sys, types

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "notion_state.json")
RESERVED = {"index.md", "log.md", "AGENTS.md", "GRANSKA.md", "README.md"}


def las(p):
    t = open(p, encoding="utf-8").read()
    if not t.startswith("---\n"):
        return None, t, t
    e = t.index("\n---\n", 4)
    try:
        return yaml.safe_load(t[4:e]) or {}, t[e + 5:], t
    except yaml.YAMLError:
        return None, t, t


def alla(bundle):
    ut = {}
    for d, ds, fs in os.walk(bundle):
        ds[:] = [x for x in ds if not x.startswith(".")]
        for f in fs:
            if f.endswith(".md") and f not in RESERVED:
                p = os.path.join(d, f)
                fm, body, rå = las(p)
                if fm and fm.get("type"):
                    ut["/" + os.path.relpath(p, bundle).replace(os.sep, "/")] = (fm, body, hashlib.sha256(rå.encode()).hexdigest()[:16])
    return ut


def tier(fm):
    sys.path.insert(0, HERE)
    import datetime
    def ts(v):
        if v is None: return None
        if isinstance(v, datetime.datetime): return v.replace(tzinfo=v.tzinfo or datetime.timezone.utc)
        if isinstance(v, datetime.date): return datetime.datetime(v.year, v.month, v.day, tzinfo=datetime.timezone.utc)
        s = str(v); s = s + "T00:00:00Z" if len(s) == 10 else s
        return datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
    g = fm.get("generated") or {}
    gat = ts(g.get("at")) if isinstance(g, dict) else None
    v = fm.get("verified") or []
    v = [v] if isinstance(v, dict) else v
    cur = [e for e in v if isinstance(e, dict) and e.get("by") and e.get("at") and (gat is None or ts(e["at"]) >= gat)]
    if any(str(e["by"]).startswith("human:") for e in cur): return "granskad av människa"
    return "maskinbekräftad" if cur else "overifierad"


LINK = re.compile(r"(?<!!)\[([^\]]*)\]\(([^)\s]+)\)")


def lankar(r, body, fm):
    import posixpath
    out = []
    for _, t in LINK.findall(body):
        if re.match(r"^[a-z][a-z0-9+.-]*:", t) or not t.split("#")[0].endswith(".md"):
            continue
        base = "/" if t.startswith("/") else posixpath.dirname(r)
        out.append(posixpath.normpath(posixpath.join(base, t.split("#")[0])))
    return out


def notion_text(body, maxlen):
    t = "\n".join(l for l in body.split("\n") if not l.startswith("!["))
    t = LINK.sub(lambda m: m.group(1) if not re.match(r"^https?:", m.group(2)) else m.group(0), t)
    t = re.sub(r"(?m)^\[\^[^\]]+\]:.*$", "", t)
    t = re.sub(r"\[\^[^\]]+\]", "", t)
    t = re.sub(r"(?m)^# ", "## ", t).strip()
    if len(t) > maxlen:
        t = t[:maxlen].rsplit("\n", 1)[0] + "\n\n*(Avkortat. Hela texten finns i grafen.)*"
    return t


def egenskaper(r, fm):
    g = fm.get("generated") or {}
    at = str(g.get("at", "")) if isinstance(g, dict) else ""
    ls = fm.get("x-wlm-lucka-status") or ("fylld" if fm.get("x-wlm-bud") else ("oppen" if fm.get("type") == "Lucka" else None))
    e = {"Titel": str(fm.get("title", r))[:200], "Sökväg": r, "Typ": fm["type"], "Register": fm.get("x-wlm-register") or None,
         "Status": fm.get("status", "stable"), "Förtroende": tier(fm), "Beskrivning": str(fm.get("description", ""))[:1900],
         "Skriven av": str(g.get("by", "")) if isinstance(g, dict) else "",
         "Lucka": {"oppen": "öppen", "fylld": "fylld"}.get(ls) if ls else None,
         "Röst": fm.get("x-wlm-rost") or None,
         "Synlighet": fm.get("x-wlm-synlighet") if fm.get("type") == "Bild" else None}
    if at[:10]:
        e["date:Datum:start"] = at[:10]; e["date:Datum:is_datetime"] = 0
    return {k: v for k, v in e.items() if v is not None}


def state():
    return json.load(open(STATE, encoding="utf-8")) if os.path.exists(STATE) else {"sidor": {}}


def ut(a):
    B, S = alla(a.bundle), state()
    res = {"skapa": [], "uppdatera": [], "ta_bort": [], "lankar": {}}
    for r, (fm, body, h) in sorted(B.items()):
        s = S["sidor"].get(r)
        if s and s.get("hash") == h:
            continue
        post = {"sokvag": r, "hash": h, "egenskaper": egenskaper(r, fm), "text": notion_text(body, a.max_text),
                "lankar": sorted({x for x in lankar(r, body, fm) if x in B and x != r}),
                "inlankar": sorted(q for q, (fq, bq, _) in B.items() if q != r and r in lankar(q, bq, fq))}
        if s:
            post["page"] = s["page"]; res["uppdatera"].append(post)
        else:
            res["skapa"].append(post)
    res["ta_bort"] = [{"sokvag": r, "page": s["page"]} for r, s in S["sidor"].items() if r not in B]
    # karta sökväg -> page för alla kända (så att relationer kan sättas)
    res["lankar"] = {r: s["page"] for r, s in S["sidor"].items() if r in B}
    json.dump(res, sys.stdout, ensure_ascii=False, indent=1)


def spara(a):
    S = state()
    for x in json.load(open(a.__dict__["in"], encoding="utf-8")):
        if x.get("borttagen"):
            S["sidor"].pop(x["sokvag"], None); continue
        S["sidor"][x["sokvag"]] = {"page": x["page"], "hash": x["hash"]}
    open(STATE, "w", encoding="utf-8", newline="\n").write(json.dumps(S, ensure_ascii=False, indent=1, sort_keys=True))
    print(len(S["sidor"]), "sidor i tillståndet")


def in_(a):
    sys.path.insert(0, os.path.join(HERE, "redigera"))
    import app
    app.A = types.SimpleNamespace(bundle=os.path.abspath(a.bundle), cache=os.path.join("/tmp", "okf_cache_notion"))
    B, S = alla(a.bundle), state()
    svar, loggrader = [], []
    for x in json.load(open(a.__dict__["in"], encoding="utf-8")):
        r, m = x["sokvag"], []
        if r not in B:
            svar.append({"sokvag": r, "meddelande": "Begreppet finns inte längre i grafen; inget fördes in."}); continue
        andrad = S["sidor"].get(r, {}).get("hash") not in (None, B[r][2])
        try:
            for falt, fn in (("godkann", lambda: app.g_godkann({"id": r, "val": "ok"})),
                             ("inte_relevant", lambda: app.g_godkann({"id": r, "val": "bort"})),
                             ("bildval", lambda: app.g_godkann({"id": r, "val": x["bildval"], "taggar": (B[r][0].get("x-wlm-taggar") or B[r][0].get("x-wlm-taggforslag") or [])}))):
                if x.get(falt):
                    if andrad:
                        m.append(f"{falt}: inte infört, begreppet ändrades i grafen efter att du såg det. Titta igen och kryssa på nytt.")
                    else:
                        loggrader.append(fn()); m.append(f"{falt}: infört")
            if (x.get("kommentar") or "").strip():
                res = app.g_kommentar({"id": r, "text": x["kommentar"]})
                loggrader.append(res if isinstance(res, str) else res[0]); m.append("kommentar: införd" + (" (blev en lucka)" if not isinstance(res, str) else ""))
            if (x.get("bud") or "").strip():
                if B[r][0].get("type") != "Lucka":
                    m.append("bud: bara luckor kan få bud")
                else:
                    res = app.g_fyll({"id": r, "text": x["bud"], "pastaende": x.get("budslag") or "minne", "foljdluckor": x.get("nya_luckor") or ""})
                    loggrader.append(res[0]); m.append("bud: infört" + (" med nya luckor" if (x.get("nya_luckor") or "").strip() else ""))
            elif (x.get("nya_luckor") or "").strip():
                p = os.path.join(app.A.bundle, r.lstrip("/"))
                for rad in [l.strip() for l in x["nya_luckor"].split("\n") if l.strip()]:
                    ny = app.ny_lucka_fil(rad[:90], rad, uppstod=p)
                    loggrader.append(f"Michael öppnade luckan [{app.titel(ny)}]({os.path.relpath(ny, app.A.bundle)}) från [{B[r][0].get('title')}]({r.lstrip('/')}).")
                m.append("nya luckor: införda")
        except Exception as e:
            m.append(f"fel: {e}")
        svar.append({"sokvag": r, "meddelande": "; ".join(m) or "inget att föra in"})
    if loggrader:
        app.logga(["* **Update**: " + l + " (via Notion)" for l in loggrader])
    json.dump(svar, sys.stdout, ensure_ascii=False, indent=1)


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    u = sp.add_parser("ut"); u.add_argument("--bundle", required=True); u.add_argument("--max-text", type=int, default=1200)
    s = sp.add_parser("spara"); s.add_argument("--bundle", required=True); s.add_argument("--in", required=True)
    i = sp.add_parser("in"); i.add_argument("--bundle", required=True); i.add_argument("--in", required=True)
    a = ap.parse_args()
    {"ut": ut, "spara": spara, "in": in_}[a.cmd](a)


if __name__ == "__main__":
    main()
