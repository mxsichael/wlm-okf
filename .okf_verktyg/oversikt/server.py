#!/usr/bin/env python3
"""Läsande webbserver för översikten. Serverar bara index.html och filerna i datamappen
(status.json, historik.jsonl, utdrag/*.txt). Ingen skrivning, ingen mapplistning, ingen åtkomst till arkivet.

Kör:  python -I server.py --data <utdatamapp> --port 8091 [--adress 0.0.0.0]
"""
import argparse, http.server, json, mimetypes, os
from pathlib import Path

KOD = Path(__file__).resolve().parent


def hanterare(data: Path):
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            sokv = self.path.split("?", 1)[0]
            if sokv in ("/", "/index.html"):
                return self.skicka(KOD / "index.html")
            if sokv == "/halsa":
                return self.svar(200, b'{"ok":true}', "application/json")
            rel = sokv.lstrip("/")
            if rel in ("status.json", "historik.jsonl") or (rel.startswith("utdrag/") and rel.endswith(".txt")):
                f = (data / rel).resolve()
                if data.resolve() in f.parents and f.is_file():
                    return self.skicka(f)
            self.svar(404, "Finns inte".encode(), "text/plain; charset=utf-8")

        def skicka(self, f: Path):
            typ = mimetypes.guess_type(f.name)[0] or "text/plain"
            if typ.startswith("text/") or f.suffix in (".json", ".jsonl"):
                typ = ("application/json" if f.suffix == ".json" else typ if typ.startswith("text/") else "text/plain") + "; charset=utf-8"
            self.svar(200, f.read_bytes(), typ)

        def svar(self, kod, kropp, typ):
            self.send_response(kod)
            self.send_header("Content-Type", typ)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(kropp)

        def log_message(self, *a):
            pass
    return H


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--port", type=int, default=8091)
    ap.add_argument("--adress", default="0.0.0.0")
    a = ap.parse_args()
    srv = http.server.ThreadingHTTPServer((a.adress, a.port), hanterare(Path(a.data)))
    print(f"Översikt på http://{a.adress}:{a.port}/  (data: {a.data})")
    srv.serve_forever()


if __name__ == "__main__":
    main()
