# Lägger in Michaels val från grafen i bundlen.
# Kör: python3 -I godkann.py <bundle> <godkannanden.txt>
# Rader:  <tid> </sökväg.md> [ok|visas|referens|bort] [taggar: a; b]  (titel)
import sys, os, re, json, yaml

ROOT, TXT = sys.argv[1], sys.argv[2]
MICHAEL = "human:michael-johansson"


def set_key(fm_txt, key, line_block):
    """Ersätt en toppnivånyckel (med ev. indenterade rader under) eller lägg till den sist."""
    pat = re.compile(rf"(?m)^{re.escape(key)}:.*(?:\n[ -].*)*")
    if pat.search(fm_txt):
        return pat.sub(lambda m: line_block, fm_txt, count=1)
    return fm_txt + "\n" + line_block


n = 0
logg = []
for line in open(TXT, encoding="utf-8"):
    m = re.match(r"^(\S+Z)\s+(/\S+\.md)(?:\s+(ok|visas|referens|bort))?(?:\s+taggar:\s*(.*?))?\s*(?:\(.*\))?\s*$", line.strip())
    if not m:
        continue
    at, rel, val, taggar = m.groups()
    val = val or "ok"
    p = os.path.join(ROOT, rel.lstrip("/"))
    if not os.path.exists(p):
        print("saknas:", rel); continue
    t = open(p, encoding="utf-8").read()
    end = t.index("\n---\n", 4)
    fm_txt, rest = t[4:end], t[end:]
    fm = yaml.safe_load(fm_txt)
    v = fm.get("verified")
    lst = [] if v is None else (v if isinstance(v, list) else [v])
    lst.append({"by": MICHAEL, "at": at})
    fm_txt = set_key(fm_txt, "verified", "verified:\n" + "\n".join(f'  - {{by: "{e["by"]}", at: "{e["at"]}"}}' for e in lst))
    if fm.get("type") == "Bild" and val != "ok":
        fm_txt = set_key(fm_txt, "x-wlm-synlighet", f"x-wlm-synlighet: {val}")
        tg = [x.strip() for x in (taggar or "").split(";") if x.strip()]
        fm_txt = set_key(fm_txt, "x-wlm-taggar", "x-wlm-taggar: " + json.dumps(tg, ensure_ascii=False))
        fm_txt = set_key(fm_txt, "status", "status: " + ("deprecated" if val == "bort" else "stable"))
    elif fm.get("status") == "draft":
        fm_txt = set_key(fm_txt, "status", "status: stable")
    open(p, "w", encoding="utf-8", newline="\n").write("---\n" + fm_txt + rest)
    logg.append(f"* **Update**: Michael {'valde ' + val + ' för' if val != 'ok' else 'godkände'} [{fm.get('title', rel)}]({rel.lstrip('/')}).")
    n += 1

if logg:
    lp = os.path.join(ROOT, "log.md")
    old = open(lp, encoding="utf-8").read() if os.path.exists(lp) else "# Logg\n"
    dag = sorted(l[:10] for l in open(TXT, encoding="utf-8") if re.match(r"^\d{4}-\d\d-\d\d", l))[-1]
    head, _, tail = old.partition("\n\n")
    if tail.startswith(f"## {dag}\n"):
        tail = tail[len(f"## {dag}\n"):]
    open(lp, "w", encoding="utf-8", newline="\n").write(f"{head}\n\n## {dag}\n" + "\n".join(logg) + "\n" + tail)
print(n, "begrepp uppdaterade")
