"""Preview one local project's releases or build an offline release reader."""
import argparse
from io import BytesIO
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys


__version__ = "0.0.1"
SITE_DIRS = (".", "public", "dist", "build", "docs")
TAG = re.compile(r"v(\d+)\.(\d+)\.(\d+)([a-z]?)")
HERE = Path(__file__).resolve().parent


class Unavailable(Exception):
    pass


def local_env():
    return dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")


def git(root, *args, data=None):
    try:
        return subprocess.run(["git", *args], cwd=root, input=data, capture_output=True, env=local_env(),
                              check=True, timeout=15).stdout
    except (OSError, subprocess.SubprocessError) as error:
        raise Unavailable("Cannot read the local Git history. Check the repository and retry.") from error


def tree(root, revision):
    """Only regular, non-hidden files. Never follow a tagged symlink or submodule."""
    for row in git(root, "ls-tree", "-rlz", revision).split(b"\0"):
        if not row:
            continue
        fields, raw = row.split(b"\t", 1)
        mode, kind, oid, size = fields.split()
        path = Path(os.fsdecode(raw))
        if (mode in (b"100644", b"100755") and kind == b"blob"
                and not any(part.startswith(".") for part in path.parts)):
            yield path, oid.decode(), int(size)


def tag_key(name):
    major, minor, patch, suffix = TAG.fullmatch(name).groups()
    return int(major), int(minor), int(patch), suffix


def tags(root, *, notes=False):
    """Return numbered commit tags, oldest version first. Never check out a tag."""
    fields = ("%(refname:strip=2) %(objectname) %(*objectname) %(creatordate:short) "
              "%(objecttype) %(*objecttype) %(contents:subject)")
    if notes:
        fields += "%00%(contents:body)"
    rows = git(root, "for-each-ref", "--format=" + fields + "%00", "refs/tags")
    result = []
    records = iter(rows.decode(errors="replace").rstrip("\n").split("\0"))
    for header in records:
        if not header:
            break
        header = header.lstrip("\n")
        body = next(records) if notes else ""
        name, oid, target, date, kind, peeled, subject = header.split(" ", 6)
        if TAG.fullmatch(name) and (peeled or kind) == "commit":
            item = dict(name=name, ref=oid, commit=target or oid, date=date, subject=subject.strip())
            if notes:
                item["notes"] = body.strip()
            result.append(item)
    return sorted(result, key=lambda row: tag_key(row["name"]))


def add_changelogs(root, releases):
    """Prefer the matching section at that commit, falling back to the tag message."""
    if not releases:
        return
    paths = "".join(item["commit"] + ":CHANGELOG.md\n" for item in releases)
    stream = BytesIO(git(root, "cat-file", "--batch", data=paths.encode()))
    for item in releases:
        header = stream.readline().split()
        if header[-1] == b"missing":
            continue
        content = stream.read(int(header[-1]))
        stream.read(1)  # Git terminates each blob with a newline.
        if header[1] != b"blob":
            continue
        version = re.escape(item["name"][1:])
        match = re.search(r"^## +(?:\[v?" + version + r"\]|v?" + version + r"(?=\s|$))"
                          r"[^\n]*\n(.*?)(?=^## |^\[[^\n]+\]: |\Z)",
                          content.decode(errors="replace"), re.M | re.S)
        if match and match[1].strip():
            item["notes"] = match[1].strip()
            # Some projects give the release a reader-facing title above the changes.
            title, _, changes = item["notes"].partition("\n")
            if not title.startswith(("#", "-", "*")) and changes.lstrip().startswith("### "):
                item["tagSubject"] = item["subject"]
                item["subject"] = title.strip()
                item["notes"] = changes.strip()


def catalog(root):
    releases = tags(root, notes=True)
    if not releases:
        raise Unavailable("No local numbered release tags found. Expected a tag such as v1.2.3.")
    add_changelogs(root, releases)
    return releases


def reader(root, releases, *, preview=False, nonce=""):
    data = json.dumps(dict(project=root.name, releases=releases, preview=preview))
    html = (HERE / "reader.html").read_text(encoding="utf-8")
    for filename in ("reader.css", "notes.js", "reader.js"):
        html = html.replace("/* " + filename + " */", (HERE / filename).read_text(encoding="utf-8"))
    return html.replace("NONCE", nonce).replace("/* catalog */", data.replace("<", "\\u003c"))


def project_root(path):
    if not path.is_dir():
        raise Unavailable(f"Directory does not exist: {path}")
    if not shutil.which("git"):
        raise Unavailable("Git is required. Install Git and try again.")
    try:
        top = git(path, "rev-parse", "--show-toplevel")
    except Unavailable as error:
        raise Unavailable("Run inside a Git working tree or supply a project directory.") from error
    return Path(os.fsdecode(top.rstrip(b"\n"))).resolve()


def detect_site(root, commit):
    """Only inspect published entry points in Git, never an untracked local build."""
    paths = [(Path(folder) / "index.html").as_posix() for folder in SITE_DIRS]
    listing = git(root, "ls-tree", "-z", commit, "--", *paths)
    found = set()
    for row in listing.split(b"\0"):
        if row.startswith((b"100644 blob ", b"100755 blob ")):
            found.add(os.fsdecode(row.split(b"\t", 1)[1]))
    if len(found) > 1:
        options = ", ".join(sorted(str(Path(name).parent) for name in found))
        raise Unavailable(f"Multiple tagged sites found. Choose a folder with --preview DIR ({options}) "
                          "or use --notes.")
    if found:
        return Path(found.pop()).parent
    return None


def interactive_desktop():
    """Only launch a browser for a person running the command locally."""
    if not all(stream and stream.isatty() for stream in (sys.stdin, sys.stdout)):
        return False
    env = os.environ
    remote = ("SSH_CONNECTION", "SSH_CLIENT", "SSH_TTY")
    if env.get("TERM") == "dumb" or any(env.get(key) for key in remote):
        return False
    if any(env.get(key, "").lower() not in ("", "0", "false", "no") for key in ("CI", "HEADLESS")):
        return False
    return sys.platform in ("darwin", "win32") or bool(env.get("DISPLAY") or env.get("WAYLAND_DISPLAY"))


def export_destination(root, output):
    """Check the real parent, including aliases on case-insensitive filesystems."""
    parent = output.parent.resolve(strict=True)
    if any(directory.samefile(root) for directory in (parent, *parent.parents)):
        raise Unavailable("Choose an output file outside the viewed repository.")
    # Keep the leaf intact. Exclusive creation also rejects dangling symlinks.
    return parent / output.name


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, epilog="Only preview trusted site code.")
    parser.add_argument("project", nargs="?", type=Path, default=Path("."),
                        help="Directory inside a Git working tree")
    parser.add_argument("--version", action="version", version=f"release-viewer {__version__}")
    parser.add_argument("--no-open", action="store_true", help="Print the URL without opening a browser")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("-o", "--output", type=Path, metavar="FILE", help="Save a new offline HTML reader")
    mode.add_argument("--preview", type=Path, metavar="DIR", help="Tagged site folder relative to the root")
    mode.add_argument("--notes", action="store_true", help="Read notes without running site scripts")
    args = parser.parse_args(argv)
    try:
        root = project_root(args.project)
        if args.output is not None:
            output = export_destination(root, args.output)
            page = reader(root, catalog(root))
            with output.open("x", encoding="utf-8") as file:
                file.write(page)
            print(f"Wrote {output}")
            return

        from . import preview
        releases = catalog(root)
        folder = args.preview
        if folder is not None and (folder.is_absolute() or any(p.startswith(".") for p in folder.parts)):
            raise Unavailable("Choose a public directory relative to the repository root.")
        if folder is None and not args.notes:
            folder = detect_site(root, releases[-1]["commit"])
        preview.serve(root, releases, folder, auto=args.preview is None,
                      launch=not args.no_open and interactive_desktop())
    except FileExistsError:
        parser.error(f"{args.output} already exists. Choose a new output file.")
    except (Unavailable, OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
