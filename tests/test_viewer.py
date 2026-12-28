"""Command, catalog and read-only preview tests for Release Viewer."""
from contextlib import contextmanager, redirect_stderr, redirect_stdout
import hashlib
from http.client import parse_headers
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import webbrowser

from release_viewer import preview, updates, viewer


def fetch(site, path, *, method="GET", headers=None):
    """Run the HTTP handler against a request in memory, without binding a port."""
    fields = "".join(f"{key}: {value}\r\n" for key, value in (headers or {}).items())
    request = f"{method} {path} HTTP/1.1\r\nHost: 127.0.0.1:8000\r\n{fields}\r\n"
    connection = Mock()
    connection.makefile.return_value = BytesIO(request.encode())
    output = BytesIO()
    connection.sendall.side_effect = output.write
    server = SimpleNamespace(snapshot=site, server_port=8000)
    preview.TaggedSite(connection, ("127.0.0.1", 1234), server)
    output.seek(0)
    status = int(output.readline().split()[1])
    return status, parse_headers(output), output.read()


class CommandTests(unittest.TestCase):
    def test_detection_only_uses_regular_files_in_the_selected_commit(self):
        with patch.object(viewer, "git", return_value=(
            b"120000 blob a\tindex.html\0"
            b"100644 blob b\tpublic/index.html\0"
        )) as git:
            self.assertEqual(viewer.detect_site(Path("."), "abc"), Path("public"))
            self.assertEqual(git.call_args.args[1:5], ("ls-tree", "-z", "abc", "--"))
        with patch.object(viewer, "git", return_value=b""):
            self.assertIsNone(viewer.detect_site(Path("."), "abc"))

    def test_multiple_public_sites_require_an_explicit_choice(self):
        entries = b"100644 blob a\tindex.html\0" b"100644 blob b\tdocs/index.html\0"
        with patch.object(viewer, "git", return_value=entries), self.assertRaisesRegex(viewer.Unavailable, "--preview"):
            viewer.detect_site(Path("."), "abc")

    def test_bare_command_previews_the_newest_numbered_tag(self):
        items = [{"commit": "first"}, {"commit": "last"}]
        root = Path("/project")
        with patch.object(viewer, "project_root", return_value=root) as resolve, \
                patch.object(viewer, "tags", return_value=items), \
                patch.object(viewer, "detect_site", return_value=Path(".")) as detect, \
                patch.object(viewer, "interactive_desktop", return_value=True), \
                patch.object(preview, "serve") as serve:
            viewer.main([])
            resolve.assert_called_once_with(Path("."))
            detect.assert_called_once_with(root, "last")
            serve.assert_called_once_with(root, Path("."), auto_folder=True, include_head=False, remote=None, tag=None, open_browser=True)

    def test_notes_are_served_in_memory_by_default_without_a_site(self):
        for args, auto_open in (([], True), (["--notes"], True), (["--notes", "--no-open"], False)):
            with self.subTest(args=args), patch.object(viewer, "project_root", return_value=Path(".")), \
                    patch.object(viewer, "tags", return_value=[{"commit": "abc"}]), \
                    patch.object(viewer, "detect_site", return_value=None) as detect, \
                    patch.object(viewer, "interactive_desktop", return_value=True), \
                    patch.object(preview, "serve") as serve:
                viewer.main(args)
                self.assertEqual(detect.call_count, 0 if args else 1)
                serve.assert_called_once_with(Path("."), None, auto_folder=True, include_head=False, remote=None, tag=None, open_browser=auto_open)

    def test_version_needs_no_repository(self):
        with redirect_stdout(StringIO()) as out, self.assertRaises(SystemExit) as result:
            viewer.main(["--version"])
        self.assertEqual(result.exception.code, 0)
        self.assertEqual(out.getvalue().strip(), "release-viewer " + viewer.__version__)


class LocalRepositoryTests(unittest.TestCase):
    @contextmanager
    def repository(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        with TemporaryDirectory() as temp, patch.dict(os.environ, env, clear=True):
            root = Path(temp).resolve()

            def git(*args):
                return subprocess.check_output(
                    ["git", "-c", "user.name=Reader", "-c", "user.email=reader@example.org",
                     "-c", "core.hooksPath=" + os.devnull, *args], cwd=root)

            git("init", "--quiet")
            yield root, git

    def test_remote_preview_pins_the_offered_tag_and_keeps_the_clone_untouched(self):
        with self.repository() as (root, git), TemporaryDirectory() as tmp:
            page = root / "index.html"
            page.write_text("Old site")
            git("add", ".")
            git("commit", "-qm", "Old")
            git("tag", "-a", "v1.0.0", "-m", "Original")
            clone = Path(tmp) / "reader"
            git("clone", "-q", "--no-local", str(root), str(clone))
            local = updates.Updates(clone, False, None, None)
            remote = updates.Updates(clone, False, "origin", tmp)
            tag = local.check("v1.0.0")
            self.assertEqual(remote.check("v1.0.0")["ref"], tag["ref"])
            before = viewer.git(clone, "show-ref")
            (clone / "index.html").write_text("Draft")

            page.write_text("Updated site")
            git("commit", "--amend", "-qam", "Amended")
            # A force-pushed branch alone leaves the numbered release unchanged.
            self.assertEqual(remote.check("v1.0.0")["ref"], tag["ref"])
            git("tag", "-f", "v1.0.0")
            moved = remote.check("v1.0.0")
            self.assertNotEqual(moved["commit"], tag["commit"])
            self.assertEqual(moved["ref"], moved["commit"])
            self.assertFalse(remote.snapshots)
            git("tag", "-fa", "v1.0.0", "-m", "Revised", "-m", "New notes")
            revised = remote.check("v1.0.0")
            self.assertEqual(revised["commit"], moved["commit"])
            self.assertNotEqual(revised["ref"], moved["ref"])
            with self.assertRaisesRegex(viewer.Unavailable, "changed"):
                remote.load("v1.0.0", moved["ref"])
            self.assertFalse(remote.snapshots)
            snapshot, item = remote.load("v1.0.0", revised["ref"])
            self.assertEqual((item["commit"], item["notes"]), (revised["commit"], "New notes"))
            self.assertEqual(preview.Site(snapshot, item, Path(".")).resolve("/index.html")[0], b"Updated site")
            request = object.__new__(preview.Notes)
            request.server = SimpleNamespace(updates=remote, revisions={tag["commit"]: clone})
            request.command, request.headers = "GET", {"X-Release-Viewer": "1"}
            with patch.object(request, "reply") as reply:
                request.update({"tag": ["v1.0.0"], "ref": [revised["ref"]]})
                self.assertEqual(request.server.revisions[item["commit"]], snapshot)
                request.files({"base": [tag["commit"]], "commit": [item["commit"]]})
                self.assertEqual(json.loads(reply.call_args.args[0])["changes"]["Modified"], ["index.html"])
            self.assertEqual(local.check("v1.0.0"), tag)
            self.assertEqual(viewer.git(clone, "show-ref"), before)
            self.assertFalse((clone / ".git/FETCH_HEAD").exists())
            self.assertEqual((clone / "index.html").read_text(), "Draft")
            with self.assertRaises(viewer.Unavailable):
                viewer.git(clone, "cat-file", "-e", revised["commit"])

    def test_update_checks_require_a_known_source_and_an_explicit_viewer_request(self):
        with self.repository() as (root, git):
            with self.assertRaises(viewer.Unavailable):
                updates.Updates(root, False, "missing", None)
            local = updates.Updates(root, False, None, None)
            for name in ("HEAD", "main", "v1.2.3^{}", "--help", "../v1.2.3"):
                with self.assertRaises(viewer.Unavailable):
                    local.check(name)
            for handler in (preview.Notes, preview.Shell):
                request = object.__new__(handler)
                request.command, request.headers = "GET", {}
                with patch.object(request, "send_error") as send_error:
                    request.update({"tag": ["v1.0.0"]})
                    send_error.assert_called_once_with(403)
                    send_error.reset_mock()
                    request.files({"commit": ["HEAD"]})
                    send_error.assert_called_once_with(403)

    def test_file_history_preserves_modes_and_exports_paths_only_on_request(self):
        with self.repository() as (root, git):
            (root / "old").write_text("private contents")
            (root / "run").write_text("same contents")
            git("add", ".")
            git("commit", "-qm", "Start")
            git("tag", "v1.0.2")
            (root / "old").unlink()
            git("commit", "-qam", "Intermediate")
            odd = ".internal\n<file>"
            (root / odd).write_text("private contents")
            git("add", ".")
            git("update-index", "--chmod=+x", "run")
            git("commit", "-qm", "Finish")
            git("tag", "v1.0.10")
            (root / "draft").write_text("draft")
            self.assertNotIn(".internal", viewer.standalone(root))
            page = viewer.standalone(root, include_head=True, include_files=True, tag="v1.0.2")
            self.assertNotIn("private contents", page)
            self.assertNotIn("<file>", page)
            self.assertNotIn(git("rev-parse", "HEAD:run").decode().strip(), page)
            data = json.loads(page.split('id="catalog">')[1].split("</script>")[0])
            self.assertEqual(data["start"], "v1.0.2")
            first, last, head = data["releases"]
            self.assertEqual(head["files"], last["files"])
            self.assertEqual(viewer.file_report(last["files"], first["files"]), {
                "paths": [odd, "run"], "changes": {"Added": [odd], "Modified": ["run"], "Removed": ["old"]}})

    def test_initial_tag_selects_the_entry_point_before_site_detection(self):
        with self.repository() as (root, git), patch.object(preview, "serve") as serve:
            (root / "index.html").write_text("First")
            git("add", ".")
            git("commit", "-qm", "Old layout")
            git("tag", "v2026.12.31")
            (root / "public").mkdir()
            git("mv", "index.html", "public/index.html")
            git("commit", "-qm", "Move the site")
            git("tag", "v2027.1.1")
            viewer.main([str(root), "--no-open", "--head", "--tag", "v2026.12.31"])
            serve.assert_called_once_with(root, Path("."), auto_folder=True, include_head=True, remote=None, tag="v2026.12.31",
                                          open_browser=False)
            outside = TemporaryDirectory()
            self.addCleanup(outside.cleanup)
            output = Path(outside.name) / "export.html"
            for name in ("HEAD", "v2027.1.1~1", "v2027.1.10"):
                with self.subTest(name=name), redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                    viewer.main([str(root), "--head", "--tag", name, "-o", str(output)])
            self.assertFalse(output.exists())

    def test_amended_head_refreshes_without_replacing_the_tag_or_reading_drafts(self):
        with self.repository() as (root, git):
            page = root / "index.html"
            page.write_text("Original")
            git("add", ".")
            git("commit", "-qm", "Original")
            git("tag", "v1.0.0")
            original = git("rev-parse", "HEAD").decode().strip()
            request = object.__new__(preview.Shell)
            request.server = SimpleNamespace(root=root, include_head=True, sites=Mock(), revisions={})
            request.server.sites.open.return_value.server_port = 42100
            with patch.object(request, "reply") as reply:
                request.read("/releases.json", {})
                self.assertEqual([r["commit"] for r in json.loads(reply.call_args.args[0])], [original, original])
                page.write_text("Amended")
                git("commit", "--amend", "-qam", "Revised", "-m", "New details")
                revised = git("rev-parse", "HEAD").decode().strip()
                page.write_text("Draft")
                before = git("status", "--porcelain")
                request.read("/releases.json", {})
                items = json.loads(reply.call_args.args[0])
                self.assertEqual([(r["name"], r["commit"]) for r in items], [("v1.0.0", original), ("HEAD", revised)])
                request.command, request.headers = "GET", {"X-Release-Viewer": "1"}
                request.files({"commit": [revised], "base": [original]})
                self.assertEqual(json.loads(reply.call_args.args[0])["changes"]["Modified"], ["index.html"])
                with self.assertRaises(viewer.Unavailable):
                    request.files({"commit": [revised], "base": ["HEAD~1"]})
                request.read("/releases.json", {"tag": ["HEAD"]})
                current = json.loads(reply.call_args.args[0])
                self.assertEqual((current["commit"], current["subject"], current["notes"]),
                                 (revised, "Revised", "New details"))
                for item, expected in zip(items, [b"Original", b"Amended"]):
                    self.assertEqual(preview.Site(root, item, Path(".")).resolve("/index.html")[0], expected)
                request.server.include_head = False
                with self.assertRaises(viewer.Unavailable):
                    request.read("/releases.json", {"tag": ["HEAD"]})
                self.assertEqual(git("status", "--porcelain"), before)
                self.assertEqual(page.read_text(), "Draft")

    def test_head_can_open_a_committed_site_before_the_first_tag(self):
        with self.repository() as (root, git), patch.object(preview, "serve") as serve:
            (root / "index.html").write_text("Preview")
            git("add", ".")
            git("commit", "-qm", "First")
            for options in ([], ["--preview", "."], ["--notes"]):
                with self.subTest(options=options), redirect_stderr(StringIO()) as err:
                    with self.assertRaises(SystemExit):
                        viewer.main(["--no-open", str(root), *options])
                    self.assertIn("No local numbered", err.getvalue())
            serve.assert_not_called()
            viewer.main(["--no-open", "--head", str(root)])
            serve.assert_called_once_with(root, Path("."), auto_folder=True, include_head=True, remote=None, tag=None, open_browser=False)

    def test_explicit_project_wins_over_inherited_git_location(self):
        with self.repository() as (root, git):
            git("commit", "--allow-empty", "-qm", "Other project")
            git("tag", "v2.0.0")
            chosen = root / "chosen"
            git("init", "--template=", "-q", str(chosen))
            git("-C", str(chosen), "commit", "--allow-empty", "-qm", "Chosen project")
            git("-C", str(chosen), "tag", "v1.0.0")
            with patch.dict(os.environ, GIT_DIR=str(root / ".git"), GIT_WORK_TREE=str(root)):
                self.assertEqual(viewer.project_root(chosen), chosen)
                self.assertEqual([item["name"] for item in viewer.tags(chosen)], ["v1.0.0"])

    def test_served_notes_reread_local_tags_and_offline_notes_stay_fixed(self):
        with self.repository() as (root, git):
            git("commit", "--allow-empty", "-qm", "First")
            git("tag", "-a", "v1.0.0", "-m", "First notes")
            outside = TemporaryDirectory()
            self.addCleanup(outside.cleanup)
            export = Path(outside.name) / "export.html"
            with redirect_stdout(StringIO()), patch.object(preview, "serve") as serve:
                viewer.main(["-o", str(export), str(root)])
                serve.assert_not_called()
            request = object.__new__(preview.Notes)
            request.server = SimpleNamespace(root=root, nonce="test", include_head=False, revisions={})
            with patch.object(request, "reply") as reply:
                request.read("/", {})
                first = reply.call_args.args[0]
                self.assertIn(b'<script nonce="test">', first)
                git("tag", "-fa", "v1.0.0", "-m", "Updated notes")
                git("tag", "v1.0.1")
                request.read("/releases.json", {})
                items = json.loads(reply.call_args.args[0])
                self.assertEqual([r["subject"] for r in items], ["Updated notes", "First"])
                request.read("/", {})
                self.assertIn(b"Updated notes", reply.call_args.args[0])
                self.assertIn(b"v1.0.1", reply.call_args.args[0])
                page = export.read_bytes()
                self.assertIn(b"First notes", page)
                self.assertIn(b"system-ui", page)
                self.assertNotIn(b"@font-face", page)
                self.assertNotIn(b"data:font/", page)
                self.assertNotIn(b"v1.0.1", export.read_bytes())

    def test_seek_in_tagged_media_from_memory_git_and_lfs(self):
        data = hashlib.shake_256(b"tagged media").digest(256 * 1024)
        digest = hashlib.sha256(data).hexdigest()
        with self.repository() as (root, git), patch.object(viewer, "media_directory", return_value=root / ".cache"):
            (root / "index.html").write_text("Preview")
            (root / "short.mp4").write_bytes(data[:256])
            (root / "audio.mp3").write_bytes(data)
            pointer = f"version https://git-lfs.github.com/spec/v1\noid sha256:{digest}\nsize {len(data)}\n"
            (root / "cover.png").write_text(pointer)
            (root / "video.mp4").write_text(pointer)
            git("add", ".")
            git("commit", "-qm", "Media")
            git("tag", "v1.0.0")
            release = viewer.tags(root)[0]
            with self.assertRaisesRegex(viewer.Unavailable, r"cover\.png|video\.mp4"):
                preview.Site(root, release, Path("."))
            media = root / ".cache" / digest[:2] / digest[2:4] / digest
            media.parent.mkdir(parents=True)
            media.write_bytes(data)
            site = preview.Site(root, release, Path("."))
            self.assertEqual(fetch(site, "/cover.png")[2], data)
            for path, size, start in (("/short.mp4", 256, 17), ("/audio.mp3", len(data), 70031),
                                      ("/video.mp4?v=1", len(data), 131073)):
                with self.subTest(path=path):
                    end = start + 75
                    status, headers, body = fetch(site, path, headers={"Range": f"bytes={start}-{end}"})
                    self.assertEqual(status, 206)
                    self.assertEqual(headers["Accept-Ranges"], "bytes")
                    self.assertEqual(headers["Content-Range"], f"bytes {start}-{end}/{size}")
                    self.assertEqual(headers["Content-Length"], "76")
                    self.assertEqual(body, data[start:end + 1])
                    self.assertEqual(fetch(site, path)[2], data[:size])
            media.write_bytes(b"x" * len(data))
            status, _, body = fetch(site, "/video.mp4", headers={"Range": "bytes=0-1"})
            self.assertEqual(status, 503)
            self.assertIn(b"damaged", body)

    def test_wiki_uses_the_tagged_app_documents_and_linked_media(self):
        with self.repository() as (root, git):
            for name, content in {
                "README.md": "# Sample",
                "docs/work.md": "[Study](../art/first%20study.png) [Other](https://[bad)",
                "art/first study.png": "tagged",
                "art/masks/light.png": "mask",
                "art/private.txt": "not linked",
                "unrelated/photo.jpg": "unrelated",
                "wiki/index.html": '<script src="/wiki/wiki.js"></script>',
                "wiki/details.html": "details",
                "wiki/wiki.js": "fetch('/catalog.json')",
                "wiki/server.py": "raise AssertionError",
            }.items():
                path = root / name
                path.parent.mkdir(exist_ok=True)
                path.write_text(content, encoding="utf-8")
            git("add", ".")
            git("commit", "-qm", "Study")
            self.assertIsNone(viewer.detect_site(root, "HEAD"))
            (root / "wiki/wiki.js").write_text(
                "fetch('/catalog.json').then(r => r.json()).then(data => show(data.notes, data.assets))")
            git("commit", "-qam", "Use the document and media catalog")
            git("tag", "v1.0.0")
            (root / "art/first study.png").write_bytes(b"draft")
            (root / "wiki/wiki.js").write_text("draft")
            before = git("status", "--porcelain")
            with patch.object(preview, "serve") as serve:
                viewer.main(["--no-open", str(root / "docs")])
                serve.assert_called_once_with(root, Path("wiki"), auto_folder=True, include_head=False, remote=None, tag=None, open_browser=False)
            release = viewer.tags(root)[0]
            site = preview.Site(root, release, Path("wiki"))
            catalog = json.loads(site.resolve("/catalog.json")[0])
            self.assertEqual(set(catalog["notes"]), {"README.md", "docs/work.md"})
            self.assertEqual(set(catalog["assets"]), {"art/first study.png", "art/masks/light.png"})
            self.assertEqual(site.resolve("/art/first study.png")[0], b"tagged")
            self.assertEqual(site.resolve("/details/index.html")[0], b"details")
            self.assertNotIn("/wiki/server.py", site.files)
            self.assertNotIn("/unrelated/photo.jpg", site.files)
            self.assertEqual(git("status", "--porcelain"), before)

    def test_wiki_serves_linked_audio_and_captions_without_system_mime_types(self):
        with self.repository() as (root, git), \
                patch.object(preview.mimetypes, "guess_type", return_value=(None, None)):
            assets = {"audio/a.m4a": "audio/mp4", "audio/a.vtt": "text/vtt",
                      "music/b.flac": "audio/flac", "transcripts/b.vtt": "text/vtt"}
            private = {"unrelated/private.flac", "unrelated/private.vtt", "transcripts/private.mp4"}
            files = {
                "README.md": "[A](audio/a.m4a) [B](music/b.flac) [Captions](transcripts/b.vtt)",
                "wiki/index.html": "Listen",
                "wiki/wiki.js": "fetch('/catalog.json').then(r => r.json()).then(c => show(c.notes, c.assets))",
            }
            files.update(dict.fromkeys(assets, "tagged"))
            files.update(dict.fromkeys(private, "unlinked"))
            for name, content in files.items():
                path = root / name
                path.parent.mkdir(exist_ok=True)
                path.write_text(content)
            git("add", ".")
            git("commit", "-qm", "Captioned audio")
            git("tag", "v1.0.0")
            site = preview.Site(root, viewer.tags(root)[0], Path("wiki"))
            self.assertCountEqual(json.loads(site.resolve("/catalog.json")[0])["assets"], assets)
            for name, mime in assets.items():
                status, headers, body = fetch(site, "/" + name, headers={"Range": "bytes=1-3"})
                self.assertEqual(headers.get_content_type(), mime)
                self.assertEqual((status, body), (200, b"tagged") if name.endswith(".vtt") else (206, b"agg"))
            for name in private:
                self.assertEqual(fetch(site, "/" + name)[0], 404)

    def test_preview_from_a_subdirectory_ignores_unpublished_files(self):
        with self.repository() as (root, git):
            site = root / "public"
            nested = site / "site files"
            nested.mkdir(parents=True)
            page, changelog = site / "index.html", root / "CHANGELOG.md"
            page.write_text("Published site", encoding="utf-8")
            changelog.write_text("## [0.0.1]\nPublished notes\n", encoding="utf-8")

            git("add", "public/index.html", "CHANGELOG.md")
            git("commit", "--quiet", "-m", "Create site")
            git("tag", "-a", "v0.0.1", "-m", "First site")
            page.write_text("Draft site", encoding="utf-8")
            changelog.write_text("Draft notes", encoding="utf-8")
            (root / "index.html").write_text("Local build", encoding="utf-8")
            before = git("status", "--porcelain")
            with patch.object(preview, "serve") as serve, \
                    patch.object(viewer, "interactive_desktop", return_value=False):
                viewer.main([str(nested)])
                serve.assert_called_once_with(root, Path("public"), auto_folder=True, include_head=False, remote=None, tag=None, open_browser=False)
            snapshot = preview.Site(root, viewer.tags(root)[0], Path("public"))
            self.assertEqual(fetch(snapshot, "/")[2], b"Published site")
            # Only the outer viewer supplies release controls and Git data.
            for path in ("/picker.js", "/releases.json", "/files.json", "/updates.json"):
                with self.subTest(path=path):
                    self.assertEqual(fetch(snapshot, path, headers={"X-Release-Viewer": "1"})[0], 404)
            notes = viewer.standalone(root)
            self.assertIn("Published notes", notes)
            self.assertNotIn("Draft notes", notes)
            self.assertEqual(git("status", "--porcelain"), before)
            self.assertEqual(page.read_text(encoding="utf-8"), "Draft site")


class BrowserTests(unittest.TestCase):
    def test_interactive_desktop_requires_a_local_terminal_and_display(self):
        def check(platform, expected, stdin=True, stdout=True, **env):
            with self.subTest(platform=platform, env=env, stdin=stdin, stdout=stdout), \
                    patch.dict(os.environ, env, clear=True), patch.object(sys, "platform", platform), \
                    patch.object(sys, "stdin") as source, patch.object(sys, "stdout") as output:
                source.isatty.return_value = stdin
                output.isatty.return_value = stdout
                self.assertEqual(viewer.interactive_desktop(), expected)

        check("darwin", True)
        check("darwin", True, CI="false", HEADLESS="0")
        check("win32", True)
        check("linux", True, DISPLAY=":0")
        check("linux", True, WAYLAND_DISPLAY="wayland-0")
        check("linux", False)
        check("darwin", False, stdin=False)
        check("darwin", False, stdout=False)
        check("darwin", False, TERM="dumb")
        for key in ("CI", "SSH_CONNECTION", "SSH_CLIENT", "SSH_TTY", "HEADLESS"):
            check("linux", False, DISPLAY=":0", **{key: "1"})

    def test_browser_opens_the_printed_address_once_for_sites_and_notes(self):
        def launch(url):
            launched.set()
            return True

        for folder, tag, suffix in ((Path("public"), None, ""), (None, None, ""),
                                    (Path("public"), "v1.0.0", "?version=v1.0.0"), (None, "v1.0.0", "#v1.0.0")):
            launched = Event()
            with self.subTest(folder=folder), patch.object(preview, "PreviewServer") as server, \
                    patch.object(webbrowser, "open_new_tab", side_effect=launch) as browser, \
                    redirect_stdout(StringIO()) as out:
                listener = server.return_value.__enter__.return_value
                listener.server_port = 43210
                preview.serve(Path("project"), folder, tag=tag, open_browser=True)
                self.assertTrue(launched.wait(2))
                url = "http://127.0.0.1:43210/" + suffix
                self.assertIn(url, out.getvalue().splitlines())
                browser.assert_called_once_with(url)
                listener.serve_forever.assert_called_once()

    def test_no_browser_on_bind_failure_or_when_embedded(self):
        with patch.object(preview, "PreviewServer") as server, patch.object(preview, "Thread") as thread, \
                redirect_stdout(StringIO()):
            preview.serve(Path("project"), None)
            server.side_effect = OSError("bind failed")
            with self.assertRaises(OSError):
                preview.serve(Path("project"), None, remote=None, open_browser=True)
            thread.assert_not_called()

    def test_browser_failure_points_to_the_printed_url(self):
        for failure in (False, webbrowser.Error("no browser"), OSError("failed")):
            with self.subTest(failure=failure), patch.object(webbrowser, "open_new_tab", side_effect=[failure]), \
                    redirect_stderr(StringIO()) as err:
                preview.open_in_browser("http://127.0.0.1:43210/")
                self.assertIn("URL", err.getvalue())


class ReleaseTests(unittest.TestCase):
    def test_numeric_tag_order_with_lightweight_and_annotated_tags(self):
        rows = (b"v0.0.10 tag10 commit10 2026-12-12 tag commit Latest\0\n"
                b"v0.0.2 commit2  2026-12-11 commit  A subject with spaces\0\n"
                b"v0.0.1 tag1 commit1 2026-12-06 tag commit Original\0\n"
                b"other other  2026-12-12 commit  Not numbered\0\n"
                b"v0.0.5 file   blob  \0\n")
        with patch.object(viewer, "git", return_value=rows):
            items = viewer.tags(Path("."))
        self.assertEqual([v["commit"] for v in items], ["commit1", "commit2", "commit10"])
        self.assertEqual(items[1]["subject"], "A subject with spaces")
        self.assertNotIn("notes", items[1])

    def test_portable_reader_uses_each_tagged_changelog_or_its_own_message(self):
        rows = (b"v0.0.1 tag1 commit1 2026-12-06 tag commit First\0Two\nlines\n\0\n"
                b"v0.0.2 tag2 commit2 2026-12-11 tag commit Second\0Fallback\0\n")
        notes = (b"## [Unreleased]\nDraft\n## [0.0.2] - 2026-12-11\n\nReadable title\n\n"
                 b"### Added\n- Literal </script> text.\n\n## [0.0.1]\nEarlier\n")
        blobs = (b"commit1:CHANGELOG.md missing\n" +
                 f"abc blob {len(notes)}\n".encode() + notes + b"\n")
        with patch.object(viewer, "git", side_effect=[rows, blobs]) as git:
            page = viewer.standalone(Path("another-project"))
        self.assertEqual(git.call_args.kwargs["data"], b"commit1:CHANGELOG.md\ncommit2:CHANGELOG.md\n")
        self.assertNotIn("Literal </script>", page)
        self.assertIn("function renderReleaseNotes(", page)
        data = json.loads(page.split('id="catalog">')[1].split("</script>")[0])
        self.assertEqual(data["project"], "another-project")
        first, second = data["releases"]
        self.assertEqual(first["notes"], "Two\nlines")
        self.assertEqual(second["subject"], "Readable title")
        self.assertEqual(second["tagSubject"], "Second")
        self.assertEqual(second["notes"], "### Added\n- Literal </script> text.")

    def test_no_release_is_invented_for_an_untagged_repo(self):
        with patch.object(viewer, "git", return_value=b""), self.assertRaises(viewer.Unavailable):
            viewer.standalone(Path("."))


class StaticPreviewTests(unittest.TestCase):
    def test_video_range_boundaries_and_full_responses(self):
        data = b"0123456789"
        site = Mock(files={"/movie.mp4": (data, len(data))})
        site.resolve.return_value = data, len(data)
        for value, expected_status, interval, expected in (
                ("bytes=0-", 206, "bytes 0-9/10", data),
                ("bytes=7-", 206, "bytes 7-9/10", b"789"),
                ("bytes=9-20", 206, "bytes 9-9/10", b"9"),
                ("bytes=-4", 206, "bytes 6-9/10", b"6789"),
                ("bytes=-30", 206, "bytes 0-9/10", data),
                ("bytes=-0", 416, "bytes */10", b""),
                ("bytes=10-", 416, "bytes */10", b""),
                ("bytes=9-3", 416, "bytes */10", b""),
                ("bytes=0-1,4-5", 200, None, data),
                ("bytes=-", 200, None, data),
                ("frames=0-1", 200, None, data),
                ("bytes=" + "9" * 5000 + "-", 200, None, data)):
            with self.subTest(value=value[:32]):
                status, headers, body = fetch(site, "/movie.mp4", headers={"Range": value})
                self.assertEqual((status, headers["Content-Range"], body), (expected_status, interval, expected))
                self.assertEqual(headers["Content-Length"], str(len(body)))
        for method, fields in (("GET", {}), ("HEAD", {"Range": "bytes=0-1"}),
                               ("GET", {"Range": "bytes=0-1", "If-Range": '"stale"'})):
            status, headers, body = fetch(site, "/movie.mp4", method=method, headers=fields)
            self.assertEqual((status, headers["Content-Length"], headers["Accept-Ranges"]), (200, "10", "bytes"))
            self.assertIsNone(headers["Content-Range"])
            self.assertEqual(body, data if method == "GET" else b"")

    def test_tag_response_includes_only_its_notes_with_a_tag_message_fallback(self):
        request = object.__new__(preview.Shell)
        items = [dict(name="v1.0.0", commit="a", notes="First message"),
                 dict(name="v1.0.1", commit="b", notes="Second message")]
        changelog = b"## [1.0.1]\n### Fixed\n- Details.\n"
        responses = [b"a:CHANGELOG.md missing\n", b"b blob %d\n" % len(changelog) + changelog + b"\n"]
        with patch.object(request, "server", create=True) as server, patch.object(request, "reply") as reply, \
                patch.object(viewer, "tags", return_value=items) as tags, \
                patch.object(viewer, "git", side_effect=responses):
            server.sites.open.return_value.server_port = 42100
            server.include_head = False
            for tag, expected in (("v1.0.0", "First message"), ("v1.0.1", "### Fixed\n- Details.")):
                request.read("/releases.json", {"tag": [tag]})
                tags.assert_called_with(server.root, notes=True)
                result = json.loads(reply.call_args.args[0])
                self.assertEqual((result["name"], result["notes"]), (tag, expected))

    def test_only_regular_public_web_files_are_read_from_the_tagged_directory(self):
        tree = (b"100644 blob ab1    5\tindex.html\0"
                b"100755 blob ab2 2048\tscripts/site.js\0"
                b"100644 blob ab3    5\t.config/data.json\0"
                b"120000 blob ab4    5\tlink.html\0"
                b"160000 commit ab5  -\tproject\0"
                b"100644 blob ab6    1\tbuild.py\0")
        with patch.object(viewer, "git", side_effect=[tree, b"ab1 blob 5\nhello\n"]) as git:
            site = preview.Site(Path("."), {"name":"v1.0.0", "commit":"abc"}, Path("web"))
        self.assertEqual(git.call_args_list[0].args[-1], "abc:web")
        self.assertEqual(git.call_args.kwargs["data"], b"ab1\n")
        self.assertEqual(set(site.files), {"/index.html", "/scripts/site.js"})
        self.assertEqual(site.resolve("/index.html"), (b"hello", 5))
        self.assertEqual(site.resolve("/scripts/site.js"), ("ab2", 2048))

    def test_preview_requires_an_entry_page(self):
        with patch.object(viewer, "git", return_value=b""), self.assertRaisesRegex(viewer.Unavailable, "index.html"):
            preview.Site(Path("."), {"name":"v1.0.0", "commit":"abc"}, Path("."))

    def test_rejects_non_public_roots_before_serving(self):
        for folder in ("/", "../elsewhere", ".git", "build/.hidden"):
            with self.subTest(folder=folder), self.assertRaises(ValueError):
                preview.serve(Path("."), Path(folder))

    def test_incomplete_git_batch_is_rejected(self):
        with patch.object(viewer, "git", return_value=b"abc blob 5\nno"), self.assertRaises(viewer.Unavailable):
            list(viewer.blobs(Path("."), {"index.html":"abc"}))

    def test_preview_rejects_writes(self):
        for handler in (preview.Shell, preview.TaggedSite, preview.Notes):
            request = object.__new__(handler)
            with patch.object(request, "send_error") as send_error:
                request.do_POST()
                self.assertEqual(send_error.call_args.args[0], 405)
