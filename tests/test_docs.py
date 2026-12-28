"""Check the documentation against the command, package and source archive."""
from contextlib import redirect_stdout
from html.parser import HTMLParser
from io import StringIO
from pathlib import Path
import re
import unittest

from release_viewer import preview, viewer


ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"


class DocumentationTests(unittest.TestCase):
    def test_guide_index_and_source_archive_include_linked_files(self):
        pages = {p.name for p in DOCS.glob("*.md")}
        index = (DOCS / "README.md").read_text(encoding="utf-8")
        links = re.findall(r"\]\(([\w.-]+\.md)(?:#[^)]*)?\)", index)
        self.assertCountEqual(links, pages - {"README.md"})
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        linked = set(re.findall(r"\]\(docs/([\w.-]+)(?:#[^)]*)?\)", readme))
        for name in linked:
            self.assertTrue((DOCS / name).is_file(), name)
        manifest = (ROOT / "MANIFEST.in").read_text(encoding="utf-8")
        included = re.findall(r"^include docs/(\S+)$", manifest, re.M)
        self.assertCountEqual(included, pages | linked)

    def test_readme_and_tab_use_the_same_phoenix_for_each_background(self):
        class Images(HTMLParser):
            def handle_starttag(self, tag, attrs):
                attrs = dict(attrs)
                if tag == "link" and attrs.get("rel") == "icon":
                    icons[attrs.get("media")] = attrs["href"]
                elif tag == "source":
                    logos[attrs.get("media")] = attrs["srcset"]
                elif tag == "img" and attrs.get("src", "").endswith(".svg"):
                    logos["(prefers-color-scheme: light)"] = attrs["src"]

        logos, icons = {}, {}
        Images().feed((ROOT / "README.md").read_text(encoding="utf-8"))
        Images().feed(preview.SHELL)
        for mode in ("light", "dark"):
            with self.subTest(mode=mode):
                media = f"(prefers-color-scheme: {mode})"
                filename = f"phoenix-{mode}.svg"
                self.assertEqual(logos.get(media), f"release_viewer/{filename}")
                self.assertEqual(icons.get(media), f"/{filename}")
                self.assertTrue((viewer.HERE / filename).is_file())

    def test_guide_matches_command_options(self):
        output = StringIO()
        with redirect_stdout(output), self.assertRaises(SystemExit) as result:
            viewer.main(["--help"])
        self.assertEqual(result.exception.code, 0)
        # Skip the usage line, which can include the test runner's own flags.
        flag = re.compile(r"(?<!\S)--?[a-zA-Z][\w-]*")
        rows = [line for line in output.getvalue().splitlines() if line.lstrip().startswith("-")]
        options = set(flag.findall(" ".join(rows)))
        guide = (DOCS / "guide.md").read_text(encoding="utf-8")
        examples = re.findall(r"(?:^|`)release-viewer\b([^`\n]*)", guide, re.M)
        documented = set(flag.findall(" ".join(examples)))
        self.assertEqual(documented, options)

    def test_uv_commands_match_package_version(self):
        version = viewer.__version__
        wheel = f"release_viewer-{version}-py3-none-any.whl"
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        guide = (DOCS / "guide.md").read_text(encoding="utf-8")
        repo = "https://github.com/ejelome/release-viewer"
        self.assertIn(f"]({repo}/tree/v{version})", readme)
        source = f"git+{repo}@v{version}"
        for command in ("uvx", "uv tool install"):
            with self.subTest(command=command):
                self.assertIn(f"{command} {source}", readme.splitlines())
        self.assertIn(f"uv tool install ./{wheel}", guide.splitlines())
        reported = re.findall(r"`release-viewer (\d+\.\d+\.\d+)`", guide)
        self.assertEqual(set(reported), {version})
        self.assertIn(f"uv tool install --reinstall ./{wheel}", guide.splitlines())
        self.assertIn(f"pip install --no-index ./{wheel}", guide)
