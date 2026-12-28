"""Preview one local project's releases or build an offline release reader."""
import argparse
from functools import lru_cache
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys


__version__ = "0.0.2"
SITE_DIRS = (".", "public", "dist", "build", "docs")
TAG = re.compile(r"v(\d+)\.(\d+)\.(\d+)([a-z]?)")
HERE = Path(__file__).resolve().parent
POINTER = re.compile(rb"version https://git-lfs.github.com/spec/v1\noid sha256:([a-f0-9]{64})\nsize (\d+)\n?")


class Unavailable(Exception):
    pass


def local_env():
    # A caller such as a Git hook can otherwise redirect every read to another
    # working tree, including the check that protects the export destination.
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    for variable in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY",
                     "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_SHALLOW_FILE", "GIT_NAMESPACE"):
        env.pop(variable, None)
    return env


def git(root, *args, data=None):
    try:
        return subprocess.run(["git", *args], cwd=root, input=data, capture_output=True, env=local_env(),
                              check=True, timeout=15).stdout
    except (OSError, subprocess.SubprocessError) as error:
        raise Unavailable("Cannot read the local Git history. Check the repository and retry.") from error


@lru_cache(maxsize=8)
def media_directory(root):
    env = git(root, "lfs", "env").decode()
    for line in env.splitlines():
        if line.startswith("LocalMediaDir="):
            return Path(line.partition("=")[2])
    raise Unavailable("Cannot locate this repository’s Git LFS cache.")


@lru_cache(maxsize=512)
def file_digest(path, mtime_ns, ctime_ns):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def media_file(root, tag, pointer, label, *, verify=True):
    digest = pointer[1].decode()
    obj = media_directory(root) / digest[:2] / digest[2:4] / digest
    if obj.is_file():
        stat = obj.stat()
        if stat.st_size == int(pointer[2]) and (
                not verify or file_digest(obj, stat.st_mtime_ns, stat.st_ctime_ns) == digest):
            return obj
    ref = "HEAD" if tag == "HEAD" else f"refs/tags/{tag}"
    raise Unavailable(f"{label} is missing or damaged. If origin has this release, "
                      f"run the following command and retry.\n\ngit lfs fetch origin {ref}")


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


def blobs(root, entries):
    """Read an ordered mapping of paths to Git blob IDs in one Git process."""
    if not entries:
        return
    ids = "".join(oid + "\n" for oid in entries.values())
    stream = BytesIO(git(root, "cat-file", "--batch", data=ids.encode()))
    for path, oid in entries.items():
        fields = stream.readline().split()
        if len(fields) != 3 or fields[:2] != [oid.encode(), b"blob"]:
            raise Unavailable("The release files could not be read.")
        data = stream.read(int(fields[2]))
        if stream.read(1) != b"\n":
            raise Unavailable("A release file was incomplete.")
        yield path, oid, data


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


def catalog(root, *, include_head=False, notes=False):
    """Keep the current commit distinct from tags, even when they point to the same commit."""
    items = tags(root, notes=notes)
    if include_head:
        try:
            row = git(root, "log", "-1", "--no-show-signature", "--format=%H%x00%cs%x00%s%x00%b", "HEAD", "--")
        except Unavailable as error:
            raise Unavailable("Cannot read HEAD. Check that the local repository has a commit.") from error
        commit, date, subject, body = row.decode(errors="replace").split("\0", 3)
        head = dict(name="HEAD", ref=commit, commit=commit, date=date, subject=subject)
        if notes:
            head["notes"] = body.strip()
        items.append(head)
    return items


def add_changelogs(root, releases):
    """Prefer the matching section at that commit, falling back to the tag message."""
    releases = [item for item in releases if item["name"] != "HEAD"]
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


def note_catalog(root, *, include_head=False):
    releases = catalog(root, include_head=include_head, notes=True)
    if not releases:
        raise Unavailable("No local numbered release tags found. Expected a tag such as v1.2.3.")
    add_changelogs(root, releases)
    return releases


def file_tree(root, commit):
    """Compare Git entries, including mode and object ID, without opening files."""
    entries = {}
    for row in git(root, "ls-tree", "-rz", commit).split(b"\0"):
        if row:
            identity, path = row.split(b"\t", 1)
            entries[path.decode(errors="surrogateescape")] = identity
    return entries


def file_report(current, previous):
    return {
        "paths": sorted(current),
        "changes": {
            "Added": sorted(current.keys() - previous.keys()),
            "Modified": sorted(p for p in current.keys() & previous.keys() if current[p] != previous[p]),
            "Removed": sorted(previous.keys() - current.keys()),
        },
    }


def starting_release(releases, tag):
    if tag is None:
        return releases[-1]
    if TAG.fullmatch(tag):
        for item in releases:
            if item["name"] == tag:
                return item
    raise Unavailable(f"No local numbered release named {tag}. Check git tag --list or omit --tag.")


def standalone(root, *, include_head=False, live=False, include_files=False, releases=None, tag=None):
    if releases is None:
        releases = note_catalog(root, include_head=include_head)
    start = starting_release(releases, tag)
    if include_files:
        # A per-export number preserves equality across nonadjacent tags and
        # reversions without embedding file contents or Git blob IDs.
        ids = {}
        for item in releases:
            current = file_tree(root, item["commit"])
            item["files"] = {path: ids.setdefault(entry, len(ids)) for path, entry in current.items()}
    data = json.dumps({"project": root.resolve().name, "releases": releases, "live": live, "start": start["name"]})
    # Repository text must never become markup or close the embedded JSON script.
    return ((HERE / "notes.html").read_text(encoding="utf-8")
            .replace("<!-- phoenix -->", (HERE / "phoenix-dark.svg").read_text(encoding="utf-8"))
            .replace("/* picker.css */", (HERE / "picker.css").read_text(encoding="utf-8"))
            .replace("/* picker.js */", (HERE / "picker.js").read_text(encoding="utf-8"))
            .replace("/* notes.js */", (HERE / "notes.js").read_text(encoding="utf-8"))
            .replace("/* details.js */", (HERE / "details.js").read_text(encoding="utf-8"))
            .replace("/* details.css */", (HERE / "details.css").read_text(encoding="utf-8"))
            .replace("/* updates.js */", (HERE / "updates.js").read_text(encoding="utf-8") if live else "")
            .replace("/* catalog */", data.replace("<", "\\u003c")))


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


def catalog_wiki(root, commit):
    """Recognize a root-mounted wiki that reads its content from /catalog.json."""
    required = {b"wiki/index.html", b"wiki/wiki.js", b"README.md"}
    listing = git(root, "ls-tree", "-z", commit, "--", "wiki/index.html", "wiki/wiki.js", "README.md")
    files = {row.split(b"\t", 1)[1] for row in listing.split(b"\0")
             if row.startswith((b"100644 blob ", b"100755 blob "))}
    if files != required:
        return False
    script = git(root, "cat-file", "blob", commit + ":wiki/wiki.js")
    return all(key in script for key in (b"/catalog.json", b".notes", b".assets"))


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
    return Path("wiki") if catalog_wiki(root, commit) else None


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
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="By default, look for a site or wiki in the latest numbered tag. "
               "If none is detected, serve the release notes. Only preview trusted site code.")
    parser.add_argument("project", nargs="?", type=Path, default=Path("."),
                        help="Directory inside the repository (default: current directory)")
    parser.add_argument("--version", action="version", version=f"release-viewer {__version__}")
    parser.add_argument("--tag", metavar="TAG",
                        help="Open a numbered tag first, keeping the complete release list")
    parser.add_argument("--head", action="store_true",
                        help="Include the current local commit (HEAD) and open it unless --tag is set")
    parser.add_argument("--remote", metavar="NAME",
                        help="Check the displayed tag against a configured remote and offer a temporary preview")
    parser.add_argument("--no-open", dest="open_browser", action="store_false",
                        help="Print the local URL without opening the default browser")
    parser.add_argument("--include-files", action="store_true",
                        help="Include tracked paths and file changes in --output, including dotfile names")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("-o", "--output", type=Path, metavar="FILE", help="Write a new offline HTML file and exit")
    mode.add_argument("--preview", type=Path, metavar="DIR", help="Tagged site folder relative to the repo root")
    mode.add_argument("--notes", action="store_true", help="Serve release notes without loading tagged JavaScript")
    args = parser.parse_args(argv)
    if args.include_files and args.output is None:
        parser.error("--include-files requires --output. Live viewers already include file history.")
    try:
        root = project_root(args.project)
        if args.output is not None:
            if args.remote is not None:
                parser.error("--remote requires a running viewer. Omit it for an offline export.")
            output = export_destination(root, args.output)
            page = standalone(root, include_head=args.head, include_files=args.include_files, tag=args.tag)
            with output.open("x", encoding="utf-8") as file:
                file.write(page)
            print(f"Wrote {args.output}")
            return

        if __package__:
            from . import preview
        else:
            import preview
        folder = args.preview
        releases = catalog(root, include_head=args.head)
        if not releases:
            raise Unavailable("No local numbered release tags found. Use --head to preview the current commit.")
        start = starting_release(releases, args.tag)
        if folder is None and not args.notes:
            folder = detect_site(root, start["commit"])
        preview.serve(root, folder, include_head=args.head, remote=args.remote, tag=args.tag,
                      auto_folder=args.preview is None, open_browser=args.open_browser and interactive_desktop())
    except FileExistsError:
        parser.error(f"{args.output} already exists. Choose a new output file.")
    except (Unavailable, OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
