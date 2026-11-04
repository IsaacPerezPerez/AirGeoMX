"""Servidor local sin dependencias externas: python server.py."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from data import AnnualData

HERE = Path(__file__).resolve().parent
STATIC = HERE / "static"
DATA = None


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, body, content_type="application/json; charset=utf-8"):
        raw = (json.dumps(body, ensure_ascii=False, allow_nan=False).encode("utf-8")
               if isinstance(body, (dict, list)) else body)
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        url = urlparse(self.path)
        path = url.path
        if path == "/api/map":
            return self.reply(200, DATA.map_data())
        if path == "/api/info":
            return self.reply(200, DATA.info_data())
        if path == "/api/metrics":
            if DATA.demo:
                return self.reply(404, {"error": "Sin métricas anuales en modo demostración"})
            return self.reply(200, DATA.metrics_data())
        if path == "/api/support":
            if DATA.demo:
                return self.reply(404, {"error": "Sin soporte territorial anual en modo demostración"})
            try:
                period = parse_qs(url.query).get('period', ['2023'])[0]
                return self.reply(200, DATA.support_data(period))
            except ValueError as exc:
                return self.reply(400, {'error': str(exc)})
        files = {"/": ("index.html", "text/html; charset=utf-8"),
                 "/style.css": ("style.css", "text/css; charset=utf-8"),
                 "/app.js": ("app.js", "application/javascript; charset=utf-8")}
        if path not in files:
            return self.reply(404, {"error": "No encontrado"})
        filename, content_type = files[path]
        raw = (STATIC / filename).read_bytes()
        if DATA.demo and filename == 'index.html':
            raw = raw.replace(b'<body>', b'<body data-mode="demo">')
            raw = raw.replace(b'<main>', '<main><div class="demo-banner" role="status">Modo demostración · 15 julio 2023, 10:00–12:00 · datos sintéticos, no mediciones · vista de coordenadas sin límites municipales</div>'.encode('utf-8'))
        return self.reply(200, raw, content_type)

    def do_POST(self):
        if urlparse(self.path).path != "/api/estimate":
            return self.reply(404, {"error": "No encontrado"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 1 or length > 4096:
                raise ValueError("Tamaño de solicitud inválido")
            payload = json.loads(self.rfile.read(length))
            result = DATA.estimate(payload["date"], int(payload["hour"]), payload["mode"],
                                   lat=float(payload["lat"]) if payload.get("lat") is not None else None,
                                   lon=float(payload["lon"]) if payload.get("lon") is not None else None,
                                   target=payload.get("target"))
            self.reply(200, result)
        except (ValueError, KeyError, TypeError) as exc:
            self.reply(400, {"error": str(exc)})


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--open", action="store_true", help="Abrir el navegador después de iniciar")
    parser.add_argument("--demo", action="store_true", help="Usar sólo la muestra sintética versionada")
    args = parser.parse_args()
    DATA = AnnualData(demo=args.demo)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"AirGeoMX {'Modo demostración · datos sintéticos' if args.demo else 'ZMVM anual'}: http://127.0.0.1:{args.port}", flush=True)
    if args.open:
        import webbrowser
        webbrowser.open(f"http://127.0.0.1:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()

