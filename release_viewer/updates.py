"""Compare a displayed revision with Git without changing the project's refs or files."""
import os
from pathlib import Path
import re
import subprocess
from tempfile import mkdtemp
from threading import Lock

if __package__:
    from . import viewer
else:
    import viewer


class Updates:
    def __init__(self, root, include_head, remote, cache):
        self.root = root
        self.include_head = include_head
        self.remote = remote
        self.cache = cache
        self.snapshots = {}
        self.lock = Lock()
        if remote is not None:
            if remote.startswith("-") or remote not in viewer.git(root, "remote").decode().splitlines():
                raise viewer.Unavailable("Choose a configured remote from git remote.")
            self.url = os.fsdecode(viewer.git(root, "remote", "get-url", remote).rstrip(b"\n"))

    def check(self, name):
        if name == "HEAD" and self.include_head:
            commit = viewer.git(self.root, "rev-parse", "--verify", "HEAD").decode().strip()
            return dict(name=name, ref=commit, commit=commit)
        if not viewer.TAG.fullmatch(name):
            raise viewer.Unavailable("Choose a numbered tag.")
        if self.remote is None:
            item = next((r for r in viewer.tags(self.root) if r["name"] == name), None)
            if not item:
                raise viewer.Unavailable(f"{name} is no longer available locally.")
            return dict(name=name, ref=item["ref"], commit=item["commit"])

        ref = "refs/tags/" + name
        try:
            rows = viewer.git(self.root, "ls-remote", "--tags", "--", self.url, ref, ref + "^{}")
        except viewer.Unavailable as error:
            raise viewer.Unavailable(f"Could not check {self.remote}. Check your connection and Git access.") from error
        ids = {key: oid for oid, key in (line.split("\t") for line in rows.decode().splitlines())
               if re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", oid)}
        if ref not in ids:
            raise viewer.Unavailable(f"{name} is unavailable on {self.remote}.")
        return dict(name=name, ref=ids[ref], commit=ids.get(ref + "^{}", ids[ref]), source=self.remote)

    def load(self, name, expected):
        """Only open the exact tag object the reader agreed to preview."""
        change = self.check(name)
        if change["ref"] != expected:
            raise viewer.Unavailable("The revision changed again. Review the new IDs before refreshing.")
        root = self.root
        items = viewer.catalog(root, include_head=name == "HEAD", notes=True)
        item = next((r for r in items if r["name"] == name and r["ref"] == expected), None)
        if item is None and self.remote and name != "HEAD":
            root = self.snapshot(name, expected)
            item = next((r for r in viewer.tags(root, notes=True) if r["name"] == name and r["ref"] == expected), None)
        if not item or item["commit"] != change["commit"]:
            raise viewer.Unavailable("The revision changed or is unavailable. Check again.")
        viewer.add_changelogs(root, [item])
        return root, item

    def snapshot(self, name, expected):
        # Fetch just the requested tag into an empty bare repository. Never update the
        # user's tags, remote-tracking branches, FETCH_HEAD, index or object store.
        with self.lock:
            key = (name, expected)
            if key in self.snapshots:
                return self.snapshots[key]
            folder = Path(mkdtemp(dir=self.cache))
            env = viewer.local_env()
            fmt = viewer.git(self.root, "rev-parse", "--show-object-format").decode().strip()
            ref = "refs/tags/" + name
            try:
                for args in (["init", "--bare", "--template=", "--object-format=" + fmt, str(folder)],
                             ["--git-dir=" + str(folder), "-c", "core.hooksPath=" + os.devnull,
                              "fetch", "--depth=1", "--no-tags", "--no-recurse-submodules",
                              "--", self.url, ref + ":" + ref]):
                    subprocess.run(["git", *args], cwd=self.root, env=env, stdin=subprocess.DEVNULL,
                                   capture_output=True, check=True, timeout=60)
            except (OSError, subprocess.SubprocessError) as error:
                raise viewer.Unavailable(f"Cannot load {name} from {self.remote}. Check Git access and retry.") from error
            if viewer.git(folder, "rev-parse", "--verify", ref).decode().strip() != expected:
                raise viewer.Unavailable("The tag moved during refresh. Check again.")
            self.snapshots[key] = folder
            return folder
