"""Serve the reader and trusted tagged pages on separate local origins."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import secrets
import subprocess
import sys
from threading import Lock, Thread
from urllib.parse import parse_qs, unquote, urlsplit
import webbrowser

from . import viewer


WEB = {".html", ".htm", ".js", ".css", ".png", ".jpg", ".jpeg", ".gif",
       ".webp", ".svg", ".ico", ".woff", ".woff2", ".json"}


class Reader(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send_body(self, data, mime, status=200):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        if hasattr(self.server, "page"):
            nonce = self.server.nonce
            policy = (f"default-src 'none'; script-src 'nonce-{nonce}'; style-src 'nonce-{nonce}'; "
                      "frame-src http://127.0.0.1:*; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        else:
            policy = ("default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
                      "script-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; form-action 'none'")
        self.send_header("Content-Security-Policy", policy)
        self.end_headers()
        if self.command == "GET":
            self.wfile.write(data)

    def do_GET(self):
        if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
            return self.send_error(400)
        url = urlsplit(self.path)
        try:
            self.read(unquote(url.path), parse_qs(url.query))
        except (BrokenPipeError, ConnectionResetError):
            pass
        except (OSError, viewer.Unavailable) as error:
            self.send_body(json.dumps({"error": str(error)}).encode(), "application/json", 503)

    do_HEAD = do_GET

    def do_POST(self):
        self.send_error(405, "This release is read-only")


class TaggedSite(Reader):
    def read(self, path, query):
        if path.endswith("/"):
            path += "index.html"
        oid = self.server.files.get(path)
        if oid is None:
            return self.send_error(404)
        mime = mimetypes.guess_type(path)[0] or "application/octet-stream"
        self.send_body(viewer.git(self.server.root, "cat-file", "blob", oid), mime)


class Shell(Reader):
    def read(self, path, query):
        if path == "/":
            return self.send_body(self.server.page, "text/html; charset=utf-8")
        item = self.server.tags.get(query.get("tag", [""])[0])
        if path != "/site" or not item or self.server.folder is None:
            return self.send_error(404)
        with self.server.lock:
            server = self.server.sites.get(item["commit"])
            if server is None:
                root, commit = self.server.root, item["commit"]
                folder = self.server.folder
                if self.server.auto:
                    folder = viewer.detect_site(root, commit)
                files = {}
                if folder is not None:
                    prefix = folder.parts
                    for name, oid, _ in viewer.tree(root, commit):
                        if name.parts[:len(prefix)] == prefix and name.suffix.lower() in WEB:
                            files["/" + name.relative_to(folder).as_posix()] = oid
                if "/index.html" not in files:
                    raise viewer.Unavailable(f"No site found for {item['name']}. Read its release notes.")
                server = ThreadingHTTPServer(("127.0.0.1", 0), TaggedSite)
                server.root, server.files = root, files
                Thread(target=server.serve_forever, args=(.1,), daemon=True).start()
                self.server.sites[commit] = server
        self.send_body(json.dumps({"port": server.server_port}).encode(), "application/json")


def open_in_browser(url):
    try:
        if webbrowser.open_new_tab(url):
            return
    except (OSError, ValueError, webbrowser.Error, subprocess.SubprocessError):
        pass
    print("Could not open a browser. Open the URL above to view the project.", file=sys.stderr)


def serve(root, releases, folder, *, auto, launch):
    with ThreadingHTTPServer(("127.0.0.1", 0), Shell) as server:
        server.root, server.folder, server.auto = root, folder, auto
        server.tags = {item["name"]: item for item in releases}
        server.lock, server.sites = Lock(), {}
        server.nonce = secrets.token_urlsafe(24)
        server.page = viewer.reader(root, releases, preview=folder is not None, nonce=server.nonce).encode()
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"{root.name} · Release Viewer\n{url}\nPress Control-C to stop.", flush=True)
        try:
            if launch:
                Thread(target=open_in_browser, args=(url,), daemon=True).start()
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            for site in server.sites.values():
                site.shutdown()
                site.server_close()
