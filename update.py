"""Adds each package's new releases to its file in `packages/`, and checks the files.

    python3 update.py          adds what's been released since
    python3 update.py check    only checks the files, against `origin/main` if it's there

A release is a tag `v0.1.2` that som's release action made: it has a note in `refs/notes/som-api`
saying its version. The repositories are only read, and nothing in them is run.
"""

import pathlib
import re
import subprocess
import sys
import tempfile

PACKAGES = pathlib.Path(__file__).parent / "packages"
NAME = re.compile(r"[a-z][a-z0-9_]*")
REPOSITORY = re.compile(r"repository (github\.com/[\w.-]+/[\w.-]+)")
RELEASE = re.compile(r"(\d+\.\d+\.\d+) ([0-9a-f]{40})")
TAG = re.compile(r"([0-9a-f]{40})\s+refs/tags/v(\d+\.\d+\.\d+)(\^\{\})?")


def git(*args, folder=None):
    done = subprocess.run(["git", *args], cwd=folder, capture_output=True, text=True, timeout=300)
    if done.returncode != 0:
        raise ValueError(f"git {args[0]}: {done.stderr.strip()}")
    return done.stdout


def order(version):
    return tuple(int(part) for part in version.split("."))


def read(name, text):
    """The repository and the releases, `(version, commit)`, a file says."""
    if not NAME.fullmatch(name):
        raise ValueError("a name is small letters, digits and `_`, a letter first")
    first, *rest = text.splitlines() or [""]
    repository = REPOSITORY.fullmatch(first)
    if not repository:
        raise ValueError("the first line is `repository github.com/owner/repo`")
    releases = []
    for line in rest:
        release = RELEASE.fullmatch(line)
        if not release:
            raise ValueError(f"not a version and its commit: `{line}`")
        if releases and order(release[1]) <= order(releases[-1][0]):
            raise ValueError(f"{release[1]} comes after {releases[-1][0]}")
        releases.append(release.groups())
    return repository[1], releases


def new_releases(name, repository, releases):
    """What `repository` has released after the last of `releases`."""
    remote = f"https://{repository}"
    tags = {}
    # An annotated tag has a second line, `^{}`, with the commit it's of.
    for commit, version, _ in TAG.findall(git("ls-remote", "--tags", remote)):
        tags[version] = commit
    last = order(releases[-1][0]) if releases else (-1,)
    found = []
    for version in sorted((v for v in tags if order(v) > last), key=order):
        commit = tags[version]
        with tempfile.TemporaryDirectory() as folder:
            git("init", "--quiet", folder)
            git("fetch", "--quiet", "--depth", "1", remote, commit, folder=folder)
            git("fetch", "--quiet", "--depth", "1", remote, "refs/notes/som-api:refs/notes/som-api", folder=folder)
            note = git("notes", "--ref=som-api", "show", commit, folder=folder)
            if note.splitlines()[0] != f"version {version}":
                raise ValueError(f"the API saved with v{version} isn't that version's")
            package = git("show", f"{commit}:@package.som", folder=folder)
        if not re.search(rf'\bname:\s*"{name}"', package):
            raise ValueError(f"the `@package.som` of v{version} doesn't call it `{name}`")
        found.append((version, commit))
    return found


def check_kept(name, text):
    """That `text` only adds lines to what `origin/main` has."""
    shown = subprocess.run(["git", "show", f"origin/main:packages/{name}"], cwd=PACKAGES.parent, capture_output=True, text=True)
    if shown.returncode == 0 and not text.startswith(shown.stdout):
        raise ValueError("what's been published stays as it is: lines are only added")


def main(only_check):
    failed = False
    files = sorted(PACKAGES.iterdir())
    if only_check:
        there = {file.name for file in files}
        had = subprocess.run(["git", "ls-tree", "--name-only", "origin/main:packages"], cwd=PACKAGES.parent, capture_output=True, text=True)
        for name in sorted(set(had.stdout.split()) - there):
            print(f"::error::{name}: a package that's been published stays")
            failed = True
    for file in files:
        try:
            text = file.read_text()
            repository, releases = read(file.name, text)
            if only_check:
                check_kept(file.name, text)
            added = new_releases(file.name, repository, releases)
            for version, commit in added:
                print(f"{file.name} {version} {commit}")
            if added and not only_check:
                file.write_text(text.rstrip("\n") + "\n" + "".join(f"{v} {c}\n" for v, c in added))
        except (ValueError, OSError, subprocess.TimeoutExpired) as wrong:
            # One package that's wrong doesn't keep the others from being updated.
            print(f"::error::{file.name}: {wrong}")
            failed = True
    return 1 if failed else 0


sys.exit(main(sys.argv[1:] == ["check"]))
