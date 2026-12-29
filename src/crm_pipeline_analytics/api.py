"""HTTP API (stdlib http.server) over PipelineService."""
from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit

from .config import Config
from .errors import PipelineError, ValidationError
from .service import PipelineService


def _int_param(query, name, default):
    raw = query.get(name, [None])[0]
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ValidationError(f"{name} must be an integer") from exc


class PipelineAPI:
    def __init__(self, service):
        self.service = service

    def handle(self, method, path, query=None, body=None):
        query, body = query or {}, body or {}
        svc = self.service
        try:
            if method == "GET" and path == "/health":
                return 200, svc.health()
            if method == "GET" and path == "/metrics":
                return 200, svc.metrics(query.get("as_of", [None])[0])
            if method == "GET" and path == "/dashboard":
                return 200, svc.dashboard(
                    query.get("as_of", [None])[0],
                    _int_param(query, "stale_days", None)
                    if "stale_days" in query else None)
            if method == "GET" and path == "/stale":
                return 200, svc.stale(
                    query.get("as_of", [None])[0],
                    _int_param(query, "stale_days", None)
                    if "stale_days" in query else None)
            if method == "GET" and path == "/deals":
                return 200, svc.list(
                    _int_param(query, "limit", 50), _int_param(query, "offset", 0),
                    query.get("stage", [None])[0], query.get("source", [None])[0],
                    query.get("owner", [None])[0])
            if method == "POST" and path == "/deals":
                return 201, svc.create(body)
            if method == "POST" and path == "/deals/import":
                return 200, svc.import_deals(body.get("deals"))
            if method == "POST" and path == "/seed":
                return 200, svc.seed(body.get("count", 120), body.get("seed", 42))
            if path.startswith("/deals/"):
                rest = unquote(path[len("/deals/"):])
                deal_id, _, action = rest.partition("/")
                if method == "GET" and not action:
                    return 200, svc.get(deal_id)
                if method == "DELETE" and not action:
                    return 200, svc.delete(deal_id)
                if method == "POST" and action == "advance":
                    return 200, svc.advance(deal_id, body.get("stage"),
                                            body.get("on"))
            return 404, {"error": f"no route for {method} {path}", "code": "not_found"}
        except PipelineError as exc:
            return exc.status, {"error": str(exc), "code": exc.code}


def serve(host="127.0.0.1", port=8094, service=None):  # pragma: no cover
    api = PipelineAPI(service or PipelineService.from_config(Config.from_env()))

    class Handler(BaseHTTPRequestHandler):
        def _reply(self, method):
            split = urlsplit(self.path)
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b"{}"
            try:
                body = json.loads(raw or b"{}")
            except json.JSONDecodeError:
                body = {}
            status, payload = api.handle(method, split.path,
                                         parse_qs(split.query), body)
            data = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            self._reply("GET")

        def do_POST(self):
            self._reply("POST")

        def do_DELETE(self):
            self._reply("DELETE")

        def log_message(self, *args):
            pass

    print(f"listening on http://{host}:{port}")
    ThreadingHTTPServer((host, port), Handler).serve_forever()
