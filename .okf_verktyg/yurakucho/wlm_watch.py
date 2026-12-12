"""WLM-bevakning (endast rapport): jämför arkivet med förra ögonblicksbilden och rapporterar nya, ändrade och borttagna filer.

  python -I wlm_watch.py --config E:\\agents\\wlm\\config\\settings_wlm.json

Skriver watch_<datum>.md och watch_<datum>_changes.csv. Tillstånd i state\\wlm_watch_index.sqlite.
Nya och ändrade filer hashas och jämförs med state\\wlm_hashar.sqlite (från dubblettscan) för att se om de är exakta kopior.
Ändrar aldrig något i arkivet.
"""
import argparse, csv, sqlite3, time
from pathlib import Path

import sys as _s, os as _o; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__)))
from wlm_gemensamt import arkiv_finns, idag, las_config, sha256, skrivbar, vandra

ap = argparse.ArgumentParser()
ap.add_argument("--config", required=True)
a = ap.parse_args()
c = las_config(a.config)
arkiv_finns(c)
t0 = time.time()
st = Path(c["tillstand"])

db = sqlite3.connect(skrivbar(c, st / "wlm_watch_index.sqlite"))
db.execute("create table if not exists fil (path text primary key, size int, mtime real)")
forra = {r[0]: (r[1], r[2]) for r in db.execute("select path, size, mtime from fil")}
forsta = not forra

nu, fel = {}, 0
for p in vandra(c):
    try:
        s = p.stat(); nu[str(p)] = (s.st_size, s.st_mtime)
    except OSError:
        fel += 1

nya = sorted(set(nu) - set(forra))
borta = sorted(set(forra) - set(nu))
andrade = sorted(p for p in set(nu) & set(forra) if nu[p][0] != forra[p][0] or abs(nu[p][1] - forra[p][1]) >= 1)

hdb = sqlite3.connect(skrivbar(c, st / "wlm_hashar.sqlite"))
hdb.execute("create table if not exists hash (path text primary key, size int, mtime real, sha text)")
kanda = {}
for path, sha in hdb.execute("select path, sha from hash"):
    kanda.setdefault(sha, path)
kopior = []
if not forsta:
    for p in nya + andrade:
        try:
            h = sha256(p)
        except OSError:
            continue
        if h in kanda and kanda[h] != p:
            kopior.append((p, kanda[h]))
        hdb.execute("insert or replace into hash values (?,?,?,?)", (p, nu[p][0], nu[p][1], h))
        kanda.setdefault(h, p)
    hdb.commit()

db.execute("delete from fil")
db.executemany("insert into fil values (?,?,?)", [(p, s, m) for p, (s, m) in nu.items()])
db.commit()

ut = Path(c["rapporter_lokalt"]); d = idag()
with open(skrivbar(c, ut / f"watch_{d}_changes.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f); w.writerow(["andring", "path", "kopia_av"])
    k = dict(kopior)
    for p in nya: w.writerow(["ny", p, k.get(p, "")])
    for p in andrade: w.writerow(["andrad", p, k.get(p, "")])
    for p in borta: w.writerow(["borttagen", p, ""])

md = [f"# Bevakning av WLM-arkivet – {d}", "", f"- Arkiv: `{c['arkiv']}`", "- Endast rapport. Ingenting i arkivet har ändrats.",
      f"- Körning: {'första ögonblicksbilden (inget att jämföra med)' if forsta else 'jämförelse mot föregående ögonblicksbild'}, {(time.time() - t0) / 60:.1f} min", "",
      "| | |", "|---|---|", f"| Filer i arkivet | {len(nu)} |", f"| Oläsbara | {fel} |"]
if not forsta:
    md += [f"| Nya | {len(nya)} |", f"| Ändrade | {len(andrade)} |", f"| Borttagna | {len(borta)} |",
           f"| Nya/ändrade som är exakta dubbletter | {len(kopior)} |"]
    for rubrik, lista in (("Nya filer", nya), ("Ändrade filer", andrade), ("Borttagna filer", borta)):
        if lista:
            md += ["", f"## {rubrik} ({len(lista)})", ""] + [f"- `{p}`" for p in lista[:200]]
            if len(lista) > 200:
                md.append(f"- … och {len(lista) - 200} till (se CSV)")
    if kopior:
        md += ["", f"## Exakta kopior av filer som redan fanns ({len(kopior)})", ""] + [f"- `{p}` = `{q}`" for p, q in kopior[:100]]
open(skrivbar(c, ut / f"watch_{d}.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
print("\n".join(md[:12]))
