"""Scrape two fixed application health endpoints and the local Grafana health API."""
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, HTTPServer

TARGETS = (
    ("frontend", "frontend", 8080, "/healthz"),
    ("backend-ready", "backend", 8000, "/ready"),
    ("grafana", "grafana", 3000, "/api/health"),
)


def available(host: str, port: int, path: str) -> int:
    connection = HTTPConnection(host, port, timeout=2)
    try:
        connection.request("GET", path)
        return int(connection.getresponse().status == 200)
    except (OSError, HTTPException):
        return 0
    finally:
        connection.close()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_response(404)
            self.end_headers()
            return
        lines = ["# TYPE aurameme_service_healthy gauge"]
        for name, host, port, path in TARGETS:
            lines.append(f'aurameme_service_healthy{{service="{name}"}} {available(host, port, path)}')
        body = ("\n".join(lines) + "\n").encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        # Probe traffic is represented by its fixed service label only.
        pass


if __name__ == "__main__":
    HTTPServer(("", 9200), Handler).serve_forever()
