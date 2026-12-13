"""Check the first release with real Git history and controlled browser startup."""
from contextlib import redirect_stderr
from io import StringIO
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from release_viewer import preview, viewer


class ReaderTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        settings = patch.dict(os.environ, env, clear=True)
        settings.start()
        self.addCleanup(settings.stop)
        self.git("init", "--template=", "-q")

    def git(self, *args):
        return subprocess.check_output(["git", "-C", self.root, "-c", "user.name=Reader",
                                        "-c", "user.email=reader@example.org", *args])

    def test_missing_tags_prevent_startup(self):
        with patch.object(preview, "serve") as serve, redirect_stderr(StringIO()) as err:
            with self.assertRaises(SystemExit):
                viewer.main([str(self.root)])
        self.assertIn("No local numbered", err.getvalue())
        serve.assert_not_called()

    def test_numeric_order_and_notes_from_each_tag(self):
        (self.root / "CHANGELOG.md").write_text("## [0.0.2]\n### Added\n- Literal </script>.\n")
        self.git("add", ".")
        self.git("commit", "-qm", "First")
        self.git("tag", "-a", "v0.0.10", "-m", "Last", "-m", "Fallback")
        self.git("tag", "v0.0.2")
        self.git("tag", "backup")
        items = viewer.catalog(self.root)
        self.assertEqual([x["name"] for x in items], ["v0.0.2", "v0.0.10"])
        self.assertEqual(items[1]["notes"], "Fallback")
        self.assertIn(r"Literal \u003c/script>", viewer.reader(self.root, items))

    def test_tagged_folder_wins_over_local_build(self):
        folder = self.root / "docs"
        folder.mkdir()
        (folder / "index.html").write_text("published")
        (folder / ".draft.html").write_text("private")
        (folder / "link.html").symlink_to("index.html")
        self.git("add", ".")
        self.git("commit", "-qm", "Docs")
        self.git("tag", "v1.2.3")
        (self.root / "index.html").write_text("draft")
        files = [p for p, _, _ in viewer.tree(self.root, "v1.2.3")]
        self.assertEqual(files, [Path("docs/index.html")])
        with patch.object(preview, "serve") as serve:
            viewer.main([str(folder), "--no-open"])
            self.assertEqual(serve.call_args.args[0], self.root)
            self.assertEqual(serve.call_args.args[2], Path("docs"))
            self.assertFalse(serve.call_args.kwargs["launch"])
            viewer.main([str(folder), "--notes"])
            self.assertIsNone(serve.call_args.args[2])
        self.assertEqual((self.root / "index.html").read_text(), "draft")

    def test_ambiguous_and_unsafe_directories(self):
        (self.root / "docs").mkdir()
        for file in ["index.html", "docs/index.html"]:
            (self.root / file).write_text("page")
        self.git("add", ".")
        self.git("commit", "-qm", "Two sites")
        self.git("tag", "v1.0.0")
        for extra in [[], ["--preview", "../docs"], ["--preview", ".git"]]:
            with self.subTest(extra=extra), redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                viewer.main([str(self.root), *extra])
