"""Gemensamt för WLM-agenterna på yurakucho. Agenterna läser arkivet och skriver bara rapporter och tillstånd.

Spärr: inget skript får skriva under arkivroten. skrivbar() vägrar alla sökvägar där.
"""
import datetime as dt
import hashlib
import json
import os
import sys
from pathlib import Path

CHUNK = 1024 * 1024


def las_config(p):
    c = json.load(open(p, encoding="utf-8"))
    for k in ("rapporter_lokalt", "tillstand"):
        Path(c[k]).mkdir(parents=True, exist_ok=True)
    return c


def _norm(p):
    return os.path.normcase(os.path.abspath(str(p))).rstrip("\\/") + os.sep


def skrivbar(c, p):
    """Returnerar p om den ligger utanför arkivet, annars avbryts körningen."""
    if _norm(p).startswith(_norm(c["arkiv"])):
        sys.exit(f"VÄGRAR: {p} ligger i arkivet {c['arkiv']}. Agenterna skriver aldrig i arkivet.")
    return Path(p)


def arkiv_finns(c):
    if not Path(c["arkiv"]).is_dir():
        sys.exit(f"Arkivet {c['arkiv']} går inte att nå. Är Synology-spegeln av H:\\wlm uppsatt? Inget kördes.")


def vandra(c):
    skip = set(c.get("hoppa_over_mappar", []))
    for dp, ds, fs in os.walk(c["arkiv"]):
        ds[:] = [d for d in ds if d not in skip]
        for f in fs:
            if f in ("Thumbs.db", ".DS_Store") or f.startswith("~$"):
                continue
            yield Path(dp) / f


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(CHUNK), b""):
            h.update(b)
    return h.hexdigest()


def stamp():
    return dt.datetime.now().strftime("%Y-%m-%d_%H%M%S")


def idag():
    return dt.date.today().isoformat()


def storlek(n):
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or u == "TB":
            return f"{n:.2f} {u}" if u != "B" else f"{n} B"
        n /= 1024


def toppmapp(c, p):
    rel = os.path.relpath(p, c["arkiv"])
    return rel.split(os.sep)[0] if os.sep in rel else "(roten)"
