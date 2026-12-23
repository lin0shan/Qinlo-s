"""简易前端开发代理
启动一个 HTTP 服务器，代理 API 请求到后端，同时提供前端静态文件。
无需 Vite/HTTPS，直接可用。
"""
import http.server
import subprocess
import sys
import urllib.request
import json
import os

BACKEND = "http://127.0.0.1:8000"
FRONTEND = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dist")
PORT = 5173

class ProxyHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=FRONTEND, **kwargs)

    def do_GET(self):
        if self.path.startswith("/api/") or self.path.startswith("/docs") or self.path.startswith("/uploads") or self.path.startswith("/openapi.json"):
            self._proxy()
        elif self.path == "/" or self.path == "":
            self.path = "/index.html"
            super().do_GET()
        else:
            super().do_GET()

    def do_POST(self):
        if self.path.startswith("/api/"):
            self._proxy()
        else:
            self.send_error(404)

    def do_PUT(self):
        if self.path.startswith("/api/"):
            self._proxy()
        else:
            self.send_error(404)

    def do_DELETE(self):
        if self.path.startswith("/api/"):
            self._proxy()
        else:
            self.send_error(404)

    def _proxy(self):
        try:
            url = BACKEND + self.path
            data = None
            length = int(self.headers.get("Content-Length", 0))
            if length > 0:
                data = self.rfile.read(length)
            req = urllib.request.Request(url, data=data, method=self.command)
            for key, val in self.headers.items():
                if key.lower() not in ("host", "content-length"):
                    req.add_header(key, val)
            resp = urllib.request.urlopen(req, timeout=30)
            self.send_response(resp.status)
            for key, val in resp.headers.items():
                if key.lower() not in ("transfer-encoding", "content-encoding"):
                    self.send_header(key, val)
            self.end_headers()
            self.wfile.write(resp.read())
        except Exception as e:
            self.send_error(502, str(e))

    def log_message(self, format, *args):
        print(f"[proxy] {args[0]}")


if __name__ == "__main__":
    print(f"Frontend proxy: http://127.0.0.1:{PORT}")
    print(f"Backend: {BACKEND}")
    httpd = http.server.HTTPServer(("127.0.0.1", PORT), ProxyHandler)
    httpd.serve_forever()