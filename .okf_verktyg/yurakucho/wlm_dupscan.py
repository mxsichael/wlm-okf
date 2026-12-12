"""WLM-dubblettscan (endast rapport): exakta dubbletter via SHA-256 i WLM-arkivet.

  python -I wlm_dupscan.py --config E:\\agents\\wlm\\config\\settings_wlm.json

Skriver duplicates_<tid>.csv och dupsummary_<tid>.md i rapportmappen och sparar hashar i
state\\wlm_hashar.sqlite (används av bevakningen). Raderar, flyttar eller ändrar aldrig något i arkivet.
"""
import argparse, csv, os, sqlite3, time
from collections import defaultdict
from pathlib import Path

import sys as _s, os as _o; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__)))
from wlm_gemensamt import arkiv_finns, las_config, sha256, skrivbar, stamp, storlek, toppmapp, vandra

ap = argparse.ArgumentParser()
ap.add_argument("--config", required=True)
a = ap.parse_args()
c = las_config(a.config)
arkiv_finns(c)
t0 = time.time()

db = sqlite3.connect(skrivbar(c, Path(c["tillstand"]) / "wlm_hashar.sqlite"))
db.execute("create table if not exists hash (path text primary key, size int, mtime real, sha text)")
kand = {r[0]: r[1:] for r in db.execute("select path, size, mtime, sha from hash")}

by_size, fel, n = defaultdict(list), [], 0
for p in vandra(c):
    try:
        st = p.stat()
        by_size[st.st_size].append((p, st.st_mtime))
        n += 1
    except OSError as e:
        fel.append((str(p), str(e)))

by_hash = defaultdict(list)
for size, ps in by_size.items():
    if len(ps) < 2:
        continue
    for p, mt in ps:
        k = kand.get(str(p))
        if k and k[0] == size and abs(k[1] - mt) < 1:
            h = k[2]
        else:
            try:
                h = sha256(p)
            except OSError as e:
                fel.append((str(p), str(e))); continue
            db.execute("insert or replace into hash values (?,?,?,?)", (str(p), size, mt, h))
        by_hash[(h, size)].append(p)
db.commit()

grupper = sorted(((k, v) for k, v in by_hash.items() if len(v) > 1), key=lambda kv: -kv[0][1] * (len(kv[1]) - 1))
ut = Path(c["rapporter_lokalt"]); s = stamp()
csvp = skrivbar(c, ut / f"duplicates_{s}.csv")
filer = slosat = 0
overlapp = defaultdict(int)
with open(csvp, "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f); w.writerow(["group_id", "hash", "size", "count", "path"])
    for gid, ((h, size), ps) in enumerate(grupper, 1):
        filer += len(ps); slosat += size * (len(ps) - 1)
        tm = sorted({toppmapp(c, p) for p in ps})
        if len(tm) > 1:
            overlapp[", ".join(tm)] += 1
        for p in sorted(ps):
            w.writerow([gid, h, size, len(ps), str(p)])

md = [f"# Dubbletter i WLM-arkivet – {s[:10]} {s[11:13]}:{s[13:15]}", "",
      f"- Rot: `{c['arkiv']}`", f"- CSV: `{csvp.name}`", "- Endast rapport. Ingenting i arkivet har ändrats.", "",
      "## Totalt", "", "| | |", "|---|---|", f"| Skannade filer | {n} |", f"| Oläsbara filer | {len(fel)} |",
      f"| Dubblettgrupper | {len(grupper)} |", f"| Filer i dubblettgrupper | {filer} |",
      f"| Överflödiga kopior | {filer - len(grupper)} |", f"| Slösat utrymme | {storlek(slosat)} |",
      f"| Tid | {(time.time() - t0) / 60:.1f} min |", "", "## De 20 största grupperna", "",
      "| # | fil (exempel) | storlek | kopior | slösat | toppmappar |", "|---|---|---|---|---|---|"]
for i, ((h, size), ps) in enumerate(grupper[:20], 1):
    md.append(f"| {i} | {ps[0].name} | {storlek(size)} | {len(ps)} | {storlek(size * (len(ps) - 1))} | {', '.join(sorted({toppmapp(c, p) for p in ps}))} |")
md += ["", "## Överlapp mellan toppmappar (antal grupper)", ""] + [f"- {k}: {v}" for k, v in sorted(overlapp.items(), key=lambda kv: -kv[1])[:30]]
open(skrivbar(c, ut / f"dupsummary_{s}.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
if fel:
    with open(skrivbar(c, ut / f"duplicates_{s}_errors.csv"), "w", newline="", encoding="utf-8-sig") as f:
        csv.writer(f).writerows([("path", "error")] + fel)
print(f"{n} filer, {len(grupper)} dubblettgrupper, {storlek(slosat)} slösat. Rapport: {csvp}")
