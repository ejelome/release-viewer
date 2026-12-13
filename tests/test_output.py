"""An export must never create a file in the project it describes."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from release_viewer import viewer


class ExportTests(unittest.TestCase):
    def test_only_new_files_outside_the_repository(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        with TemporaryDirectory() as tmp, patch.dict(os.environ, env, clear=True):
            base = Path(tmp).resolve()
            project = base / "site"
            project.mkdir()

            def git(*args):
                return subprocess.check_output(["git", "-C", project, "-c", "user.name=Reader",
                                                "-c", "user.email=reader@example.org", *args])

            git("init", "--template=", "-q")
            (project / ".example").write_text("private contents")
            git("add", ".")
            git("commit", "-qm", "Start")
            git("tag", "v1.0.0")
            (base / "alias").symlink_to(project, target_is_directory=True)
            existing = base / "saved.html"
            existing.write_text("original")
            for dest, message in [(project / "new.html", "outside"),
                                  (Path(os.path.relpath(project)) / "new.html", "outside"),
                                  (base / "alias/new.html", "outside"), (existing, "already exists")]:
                with self.subTest(dest=dest), redirect_stderr(StringIO()) as err, self.assertRaises(SystemExit):
                    viewer.main([str(project), "-o", str(dest)])
                self.assertIn(message, err.getvalue())
                self.assertFalse((project / "new.html").exists())
            with redirect_stdout(StringIO()):
                viewer.main([str(project), "--output", str(base / "new.html")])
            html = (base / "new.html").read_text()
            self.assertIn("v1.0.0", html)
            self.assertNotIn(".example", html)
            self.assertNotIn("private contents", html)
            self.assertEqual(existing.read_text(), "original")
            self.assertEqual(git("status", "--porcelain", "--ignored"), b"")
