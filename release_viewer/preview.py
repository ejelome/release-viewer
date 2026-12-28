"""Loopback-only viewer for trusted, already-built sites stored in Git."""
from contextlib import nullcontext
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import re
import secrets
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Lock, Thread
from urllib.parse import parse_qs, unquote, urljoin, urlsplit
import webbrowser

if __package__:
    from . import updates, viewer
else:
    import updates
    import viewer


MEDIA = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".mp4", ".mov", ".webm",
         ".mp3", ".ogg", ".wav", ".m4a", ".flac"}
WEB = MEDIA | {".html", ".htm", ".js", ".mjs", ".css", ".json", ".webmanifest", ".wasm",
               ".svg", ".ico", ".woff", ".woff2", ".ttf", ".otf", ".vtt"}
# The system MIME database varies by platform and Python version.
MEDIA_TYPES = {".vtt": "text/vtt", ".m4a": "audio/mp4", ".flac": "audio/flac"}
SHELL = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Release Viewer</title>
<link rel="icon" href="/phoenix-light.svg" type="image/svg+xml" media="(prefers-color-scheme: light)">
<link rel="icon" href="/phoenix-dark.svg" type="image/svg+xml" media="(prefers-color-scheme: dark)">
<link rel="stylesheet" href="/picker.css"><link rel="stylesheet" href="/live.css">
<link rel="stylesheet" href="/details.css"><script defer src="/details.js"></script>
<script defer src="/picker.js"></script><script defer src="/notes.js"></script>
<script defer src="/updates.js"></script>
<script defer src="/live.js" data-project="{}" data-notes-path="/notes/"></script>
</head><body></body></html>"""


class PreviewServer(ThreadingHTTPServer):
    # A gallery can request dozens of thumbnails as soon as its frame becomes visible.
    # The small default listen queue can drop connections before a handler sees them.
    request_queue_size = 64


def wiki_files(root, commit):
    """Build the static catalog from tagged Markdown, without running a project server."""
    entries = {path: (oid, size) for path, oid, size in viewer.tree(root, commit)}
    documents = {p.as_posix(): oid for p, (oid, _) in entries.items()
                 if p == Path("README.md") or (p.parts[0] == "docs" and p.suffix == ".md")}
    notes = {name: data.decode(errors="replace") for name, _, data in viewer.blobs(root, documents)}
    links = set()
    for name, text in notes.items():
        for href in re.findall(r'\]\(([^\s)]+)', text):
            try:
                target = urlsplit(urljoin("/" + name, href))
            except ValueError:
                continue  # Ignore malformed links in the tagged text.
            if not target.scheme and not target.netloc:
                links.add(unquote(target.path).lstrip("/"))

    # Include companion files such as masks and captions. A caption link alone
    # must not expose the rest of its folder.
    media_roots = {path.parts[0] for path in entries if len(path.parts) > 1
                   and path.suffix.lower() in MEDIA and path.as_posix() in links}
    files, assets = {}, {}
    for path, entry in entries.items():
        name, ext = path.as_posix(), path.suffix.lower()
        if path.parts[0] == "wiki" and ext in WEB:
            files["/" + name] = entry
            if ext == ".html" and len(path.parts) == 2:
                route = "/index.html" if path.stem == "index" else f"/{path.stem}/index.html"
                files[route] = entry
        elif name in documents or name == "CHANGELOG.md":
            files["/" + name] = entry
        elif ext in MEDIA or ext in {".vtt", ".txt"}:
            if name in links or (ext != ".txt" and path.parts[0] in media_roots):
                files["/" + name] = entry
                assets[name] = entry[0]
    return files, json.dumps({"notes": notes, "assets": assets}).encode()


class Site:
    """Map URL paths only to regular public files in the selected tag."""
    def __init__(self, root, release, folder, *, media_root=None):
        self.root = root
        self.media_root = media_root or root
        self.name = release["name"]
        commit = release["commit"]
        self.etag = None
        self.files = {}
        self.pointers = {}
        catalog = None
        try:
            if folder == Path("wiki") and viewer.catalog_wiki(root, commit):
                self.files, catalog = wiki_files(root, commit)
            else:
                tree = commit if folder == Path(".") else commit + ":" + folder.as_posix()
                for path, oid, size in viewer.tree(root, tree):
                    if path.suffix.lower() in WEB:
                        self.files["/" + path.as_posix()] = (oid, size)
        except viewer.Unavailable as error:
            raise viewer.Unavailable(f"Cannot read the site folder in {self.name}.") from error
        if "/index.html" not in self.files:
            raise viewer.Unavailable(f"{folder / 'index.html'} is missing in {self.name}. Choose another release.")

        # Check pointer sizes up front. Hash media only if the page actually requests it.
        small = {path: oid for path, (oid, size) in self.files.items() if size <= 1024}
        for path, _, data in viewer.blobs(root, small):
            pointer = viewer.POINTER.fullmatch(data)
            if pointer:
                try:
                    viewer.media_file(self.media_root, self.name, pointer, path[1:], verify=False)
                except viewer.Unavailable as error:
                    if self.media_root == root:
                        raise
                    raise viewer.Unavailable(f"{path[1:]} needs a Git LFS object missing from the local cache.") from error
                self.pointers[path] = pointer
            else:
                self.files[path] = (data, len(data))
        if catalog is not None:
            self.files["/catalog.json"] = (catalog, len(catalog))
            self.etag = '"' + commit + '"'
        self.resolve("/index.html")

    def resolve(self, path):
        if path not in self.pointers:
            return self.files[path]
        obj = viewer.media_file(self.media_root, self.name, self.pointers[path], path[1:])
        return obj, obj.stat().st_size


class Reader(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, content_type, size, status=200, etag=None, *, ranges=False, content_range=None):
        self.send_response(status)
        if etag:
            self.send_header("ETag", etag)
        if ranges:
            self.send_header("Accept-Ranges", "bytes")
        if content_range:
            self.send_header("Content-Range", content_range)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(size))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        if hasattr(self, "notes_nonce"):
            policy = (f"default-src 'none'; script-src 'nonce-{self.notes_nonce}'; connect-src 'self'; "
                      "style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
        elif hasattr(self.server, "snapshot"):
            policy = ("default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; "
                      "style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; "
                      "object-src 'none'; base-uri 'none'; form-action 'none'")
        else:
            policy = ("default-src 'self'; img-src 'self' data:; frame-src http://127.0.0.1:*; "
                      "object-src 'none'; frame-ancestors 'none'")
        self.send_header("Content-Security-Policy", policy)
        self.end_headers()

    def reply(self, body, content_type, status=200):
        self.send(content_type, len(body), status)
        if self.command == "GET":
            self.wfile.write(body)

    def do_GET(self):
        if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
            return self.send_error(400)
        url = urlsplit(self.path)
        try:
            if url.path == "/files.json" and hasattr(self.server, "revisions"):
                return self.files(parse_qs(url.query))
            if url.path == "/updates.json" and hasattr(self.server, "updates"):
                return self.update(parse_qs(url.query))
            self.read(unquote(url.path), parse_qs(url.query))
        except (BrokenPipeError, ConnectionResetError):
            return
        except (OSError, ValueError, viewer.Unavailable) as error:
            self.reply(json.dumps({"error": str(error)}).encode(), "application/json", 503)

    do_HEAD = do_GET

    def files(self, query):
        # Pin both ends to snapshots already offered in this session. A moved tag
        # or a declined refresh must not silently change the displayed comparison.
        if self.command != "GET" or self.headers.get("X-Release-Viewer") != "1":
            return self.send_error(403)

        def tree(key):
            commit = query.get(key, [""])[0]
            root = self.server.revisions.get(commit)
            if root is None:
                raise viewer.Unavailable("That revision is unavailable. Refresh the release list.")
            return viewer.file_tree(root, commit)

        report = viewer.file_report(tree("commit"), tree("base") if "base" in query else {})
        self.reply(json.dumps(report).encode(), "application/json")

    def update(self, query):
        # A cross-origin image, link or frame must not trigger a remote Git operation.
        if self.command != "GET" or self.headers.get("X-Release-Viewer") != "1":
            return self.send_error(403)
        name = query.get("tag", [""])[0]
        if "ref" not in query:
            item = self.server.updates.check(name)
        else:
            root, item = self.server.updates.load(name, query["ref"][0])
            if hasattr(self.server, "sites") and "notes" not in query:
                item["port"] = self.server.sites.open(item, root).server_port
            self.server.revisions[item["commit"]] = root
        self.reply(json.dumps(item).encode(), "application/json")

    def do_POST(self):
        self.send_error(405, "This release is read-only")


class Notes(Reader):
    def read(self, path, query):
        if path not in ("/", "/releases.json"):
            return self.send_error(404)
        items = viewer.note_catalog(self.server.root, include_head=self.server.include_head)
        self.server.revisions.update((item["commit"], self.server.root) for item in items)
        if path == "/releases.json":
            return self.reply(json.dumps(items).encode(), "application/json")
        page = viewer.standalone(self.server.root, releases=items, live=True)
        self.notes_nonce = self.server.nonce
        page = page.replace("<script>", f'<script nonce="{self.notes_nonce}">')
        self.reply(page.encode(), "text/html; charset=utf-8")


def byte_range(value, size):
    """Return one inclusive byte interval. Ignore unsupported or malformed requests."""
    # Bound the decimal fields before conversion, even on older Python versions.
    match = re.fullmatch(r"bytes=([0-9]{0,20})-([0-9]{0,20})", value.strip(), re.I)
    if not match or not any(match.groups()):
        return None
    first, last = match.groups()
    if not first:
        return max(0, size - int(last)), size - 1
    return int(first), min(int(last), size - 1) if last else size - 1


def copy_bytes(stream, output, start, length):
    """Seek in LFS files or skip the prefix of a Git pipe in bounded chunks."""
    if stream.seekable():
        stream.seek(start)
    else:
        while start:
            chunk = stream.read(min(start, 64 * 1024))
            if not chunk:
                return
            start -= len(chunk)
    while length:
        chunk = stream.read(min(length, 64 * 1024))
        if not chunk:
            return
        output.write(chunk)
        length -= len(chunk)


class TaggedSite(Reader):
    def read(self, path, query):
        site = self.server.snapshot
        if path.endswith("/"):
            path += "index.html"
        if path not in site.files:
            return self.send_error(404)
        item, size = site.resolve(path)
        mime = MEDIA_TYPES.get(Path(path).suffix.lower()) or mimetypes.guess_type(path)[0]
        mime = mime or "application/octet-stream"
        etag = site.etag if path == "/catalog.json" else None
        if etag and self.headers.get("If-None-Match") == etag:
            return self.send(mime, size, 304, etag)
        media = mime.startswith(("video/", "audio/"))
        interval = None
        # Media responses have no validator, so If-Range requires the complete file.
        if media and self.command == "GET" and "If-Range" not in self.headers:
            interval = byte_range(self.headers.get("Range", ""), size)
        start, length = 0, size
        if interval:
            start, end = interval
            if start > end:
                return self.send(mime, 0, 416, ranges=True, content_range=f"bytes */{size}")
            length = end - start + 1
            self.send(mime, length, 206, ranges=True, content_range=f"bytes {start}-{end}/{size}")
        else:
            self.send(mime, size, etag=etag, ranges=media)
        if self.command == "HEAD":
            return
        if isinstance(item, bytes):
            self.wfile.write(item[start:start + length])
        elif isinstance(item, Path):
            with item.open("rb") as stream:
                copy_bytes(stream, self.wfile, start, length)
        else:
            # Stream large objects without buffering the project or running checkout filters.
            with subprocess.Popen(["git", "cat-file", "blob", item], cwd=site.root,
                                  env=viewer.local_env(), stdout=subprocess.PIPE) as proc:
                copy_bytes(proc.stdout, self.wfile, start, length)


class Shell(Reader):
    def read(self, path, query):
        if path == "/":
            return self.reply(SHELL.format(escape(self.server.root.name)).encode(), "text/html; charset=utf-8")
        if path in ("/notes/", "/notes/releases.json"):
            return Notes.read(self, path[len("/notes"):], query)
        if path in ("/phoenix-light.svg", "/phoenix-dark.svg",
                    "/picker.css", "/picker.js", "/notes.js", "/updates.js", "/live.css", "/live.js",
                    "/details.css", "/details.js"):
            return self.reply((viewer.HERE / path[1:]).read_bytes(), mimetypes.guess_type(path)[0])
        if path != "/releases.json":
            return self.send_error(404)
        items = viewer.catalog(self.server.root, include_head=self.server.include_head, notes="tag" in query)
        if items and "tag" not in query:
            viewer.add_changelogs(self.server.root, items)
            self.server.revisions.update((item["commit"], self.server.root) for item in items)
            for item in items:
                item.pop("notes", None)
        if "tag" in query:
            name = query["tag"][0]
            item = next((r for r in items if r["name"] == name), None)
            if not item:
                raise viewer.Unavailable("That tag is unavailable. Choose another release.")
            viewer.add_changelogs(self.server.root, [item])
            port = self.server.sites.open(item, self.server.root).server_port
            items = dict(item, port=port)
        self.reply(json.dumps(items).encode(), "application/json")


class Origins:
    """Root-relative links and browser storage stay separate for each revision."""
    def __init__(self, handler, snapshot):
        self.handler, self.snapshot = handler, snapshot
        self.servers = {}
        self.lock = Lock()

    def open(self, release, root):
        key = release["commit"]
        with self.lock:
            if key not in self.servers:
                snapshot = self.snapshot(release, root)
                server = PreviewServer(("127.0.0.1", 0), self.handler)
                server.snapshot = snapshot
                Thread(target=server.serve_forever, args=(.1,), daemon=True).start()
                self.servers[key] = server
            return self.servers[key]

    def close(self):
        for server in self.servers.values():
            server.shutdown()
            server.server_close()
        self.servers.clear()


def open_in_browser(url):
    try:
        if webbrowser.open_new_tab(url):
            return
    except (OSError, ValueError, webbrowser.Error, subprocess.SubprocessError):
        pass
    print("Could not open a browser. Open the URL above to view the project.", file=sys.stderr)


def serve(root, folder, *, auto_folder=False, include_head=False, remote=None, open_browser=False, tag=None):
    if folder is not None and (folder.is_absolute() or any(part.startswith(".") for part in folder.parts)):
        raise ValueError("Choose a public directory relative to the repository root.")
    with TemporaryDirectory() if remote else nullcontext() as cache, \
            PreviewServer(("127.0.0.1", 0), Notes if folder is None else Shell) as server:
        server.root = root
        server.revisions = {}
        server.include_head = include_head
        server.updates = updates.Updates(root, include_head, remote, cache)
        server.nonce = secrets.token_urlsafe(24)
        if folder is None:
            label = "Release notes"
        else:
            def snapshot(item, repo):
                # Respect an explicit --preview folder. Automatic mode follows each revision.
                directory = viewer.detect_site(repo, item["commit"]) if auto_folder else folder
                if directory is None:
                    raise viewer.Unavailable("No site found for this release. Open its notes instead.")
                return Site(repo, item, directory, media_root=root)

            server.sites = Origins(TaggedSite, snapshot)
            label = f"Site preview ({folder / 'index.html'})"
        url = f"http://127.0.0.1:{server.server_port}/"
        if tag is not None:
            url += ("#" if folder is None else "?version=") + tag
        print(f"{root.name} · {label}\n{url}\nPress Control-C to stop.", flush=True)
        try:
            if open_browser:
                # The socket is listening. Some browser launchers wait for the page to load.
                Thread(target=open_in_browser, args=(url,), daemon=True).start()
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            if folder is not None:
                server.sites.close()
