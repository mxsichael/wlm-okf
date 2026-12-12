"""Bygger webbplatsen för bundlen: grafvy + själva OKF-filerna (så att LLM:er kan läsa dem) + llms.txt.

Med på webben:   alla begrepp utom bildförslag som inte är valda och bilder som valts bort.
Bilder:          'visas' får sin webbkopia med; 'referens' finns som text men utan bildfil.
Kör: python -I bygg_webb.py <bundle> <utmapp>
"""
import os, shutil, subprocess, sys, yaml

SRC, OUT = sys.argv[1], sys.argv[2]
HERE = os.path.dirname(os.path.abspath(__file__))

def fm_of(p):
    t = open(p, encoding="utf-8").read()
    if not t.startswith("---\n"): return None
    return yaml.safe_load(t[4:t.index("\n---\n", 4)])

tmp = OUT + ".tmp"
shutil.rmtree(tmp, ignore_errors=True)
okf = os.path.join(tmp, "okf")
def ign(d, names):
    top = os.path.abspath(d) == os.path.abspath(SRC)
    return [n for n in names if n.startswith(".") or n == "GRANSKA.md" or (top and n == "bilder")]
shutil.copytree(SRC, okf, ignore=ign)
ute, visade = 0, 0
for d, _, fs in os.walk(okf):
    for f in fs:
        if not f.endswith(".md"): continue
        p = os.path.join(d, f)
        fm = fm_of(p)
        if not fm or fm.get("type") != "Bild": continue
        s = fm.get("x-wlm-synlighet", "forslag")
        if s in ("forslag", "bort"):
            os.remove(p); ute += 1; continue
        if s == "visas":
            res = os.path.normpath(os.path.join(os.path.dirname(os.path.join(SRC, os.path.relpath(p, okf))), fm["resource"]))
            dst = os.path.join(okf, os.path.relpath(res, SRC))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(res, dst); visade += 1
        else:  # referens: ingen bildfil, ta bort bildraden
            t = open(p, encoding="utf-8").read()
            t = "\n".join(l for l in t.split("\n") if not l.startswith("!["))
            t = t.replace("resource: ", "x-wlm-webbkopia-utelamnad: ", 1)
            open(p, "w", encoding="utf-8", newline="\n").write(t)
subprocess.run([sys.executable, "-I", os.path.join(HERE, "efter.py"), okf, os.path.join(tmp, "index.html"), "okf/"], check=True)
os.remove(os.path.join(okf, "GRANSKA.md"))
open(os.path.join(tmp, "llms.txt"), "w", encoding="utf-8", newline="\n").write("""# WLM, Wandering Landscape Machine (Michael Johansson och Andreas Siess)

> Kunskapsbank i Open Knowledge Format (OKF v0.3) om forsknings- och konstprojektet Wandering Landscape Machine (WLM). Börja i /okf/index.md och läs /okf/AGENTS.md.

- [Bundlens startsida](/okf/index.md)
- [Läsanvisning för LLM:er](/okf/AGENTS.md)
- [Ändringslogg](/okf/log.md)
""")
shutil.rmtree(OUT, ignore_errors=True)
os.replace(tmp, OUT)
print(f"Webbplats i {OUT}. Bilder som visas: {visade}. Utelämnade bildförslag: {ute}.")
