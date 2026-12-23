"""What the registry's workflow does with the files in `packages/`.

    python3 update.py find                     the packages with something new, as JSON
    python3 update.py find <repository> <commit>    only that one, at a commit its CI passed
    python3 update.py add <folder>             adds the versions worked out, a JSON file each
    python3 update.py check                    checks a pull request's files against `origin/main`

A version isn't the package's to say. One is made of a commit of `main` that passed the package's
CI and changed something a program gets, and which number it has is worked out from what changed in the API
since the last (`version.sh`).
"""

import fnmatch
import json
import os
import pathlib
import re
import subprocess
import sys

PACKAGES = pathlib.Path(__file__).parent / "packages"
CHANGES = PACKAGES.parent / "changes"
# What a release's text can hold, with room to spare.
MOST_CHANGES = 100_000
NAME = re.compile(r"[a-z][a-z0-9_]*")
REPOSITORY = re.compile(r"repository github\.com/([\w.-]+/[\w.-]+)")
NEEDS = re.compile(r"needs ([a-z0-9@+._-]+(?: [a-z0-9@+._-]+)*)")
RELEASE = re.compile(r"(\d+\.\d+\.\d+) ([0-9a-f]{40})")
COMMIT = re.compile(r"[0-9a-f]{40}")
# What a program gets of a package: a change to anything else is no version.
CODE = ["*.som", "*.c", "*.cc", "*.cpp", "*.cxx", "*.h", "*.hpp", "*.js", "*.patch"]


def order(version):
    return tuple(int(part) for part in version.split("."))


def read(name, text):
    """What a file says: the repository, `owner/repo`, the C libraries it needs, and its versions."""
    if not NAME.fullmatch(name):
        raise ValueError("a name is small letters, digits and `_`, a letter first")
    lines = text.splitlines() or [""]
    repository = REPOSITORY.fullmatch(lines.pop(0))
    if not repository:
        raise ValueError("the first line is `repository github.com/owner/repo`")
    needs = NEEDS.fullmatch(lines[0]) if lines else None
    if needs:
        lines.pop(0)
    releases = []
    for line in lines:
        release = RELEASE.fullmatch(line)
        if not release:
            raise ValueError(f"not a version and its commit: `{line}`")
        if releases and order(release[1]) <= order(releases[-1][0]):
            raise ValueError(f"{release[1]} comes after {releases[-1][0]}")
        releases.append(release.groups())
    return repository[1], needs[1] if needs else "", releases


def ask(path):
    """What GitHub's API says at `path`."""
    done = subprocess.run(["gh", "api", path], capture_output=True, text=True, timeout=60)
    if done.returncode != 0:
        raise ValueError(f"GitHub, {path}: {done.stderr.strip()}")
    return json.loads(done.stdout)


def compared(repository, old, new):
    """Where `new` is from `old`, `ahead`, `behind`, `identical` or `diverged`, and the files between."""
    said = ask(f"repos/{repository}/compare/{old}...{new}")
    return said["status"], [file["filename"] for file in said.get("files", [])]


def new_commit(repository, releases, commit):
    """The commit to make a version of, or None: `commit`, or the last of `main` that passed."""
    if commit:
        if compared(repository, "main", commit)[0] not in ("identical", "behind"):
            raise ValueError(f"{commit} isn't on `main`")
    else:
        passed = ask(f"repos/{repository}/actions/workflows/ci.yaml/runs?branch=main&event=push&status=success&per_page=1")
        if not passed["workflow_runs"]:
            return None
        commit = passed["workflow_runs"][0]["head_sha"]
    if not releases:
        return commit
    where, files = compared(repository, releases[-1][1], commit)
    if where == "diverged":
        raise ValueError(f"{commit} doesn't come after {releases[-1][0]}: was its history rewritten?")
    # GitHub lists no more than 300.
    code = len(files) >= 300 or any(fnmatch.fnmatch(file, pattern) for file in files for pattern in CODE)
    return commit if where == "ahead" and code else None


def find(only=None, commit=None):
    """Prints what's new, and returns whether anything went wrong."""
    failed, found = False, []
    for file in sorted(PACKAGES.iterdir()):
        try:
            repository, needs, releases = read(file.name, file.read_text())
            if only and repository != only:
                continue
            new = new_commit(repository, releases, commit)
            if new:
                version, last = releases[-1] if releases else ("", "")
                found.append({"name": file.name, "repository": repository, "needs": needs, "commit": new, "version": version, "last": last})
        except (ValueError, OSError, subprocess.TimeoutExpired) as wrong:
            # One package that's wrong doesn't keep the others from being updated.
            print(f"::error::{file.name}: {wrong}", file=sys.stderr)
            failed = True
    print(json.dumps(found))
    return failed


def add(folder):
    """Adds the versions worked out, of the packages and commits `$FOUND` says and no other: working one out
    ran the package's own code, so what it says is only believed about itself."""
    for item in json.loads(os.environ["FOUND"]):
        made = pathlib.Path(folder) / f"{item['name']}.json"
        if not made.is_file():
            continue
        said = json.loads(made.read_text())
        version = said["version"]
        file = PACKAGES / item["name"]
        text = file.read_text()
        _, _, releases = read(item["name"], text)
        if (releases[-1][1] if releases else "") != item["last"]:
            print(f"{item['name']}: another run was first")
            continue
        text = text.rstrip("\n") + f"\n{version} {item['commit']}\n"
        read(item["name"], text)
        file.write_text(text)
        changes = CHANGES / item["name"] / f"{version}.md"
        changes.parent.mkdir(parents=True, exist_ok=True)
        changes.write_text(said["changes"][:MOST_CHANGES])
        print(f"{item['name']} {version}")
    return False


def check():
    """That a pull request leaves every version as it is, and adds none."""
    failed = False
    git = lambda *args: subprocess.run(["git", *args], cwd=PACKAGES.parent, capture_output=True, text=True).stdout
    before = set(git("ls-tree", "--name-only", "origin/main:packages").split())
    files = {file.name: file for file in PACKAGES.iterdir()}
    for name in sorted(before | set(files)):
        try:
            if name not in files:
                raise ValueError("a package that's been published stays")
            repository, _, releases = read(name, files[name].read_text())
            had = read(name, git("show", f"origin/main:packages/{name}"))[2] if name in before else []
            if releases != had:
                raise ValueError("versions are added by the registry, not by hand")
            ask(f"repos/{repository}/contents/@package.som")
        except (ValueError, OSError, subprocess.TimeoutExpired) as wrong:
            print(f"::error::{name}: {wrong}")
            failed = True
    return failed


def main(args):
    match args:
        case ["find"]:
            return find()
        case ["find", repository, commit] if COMMIT.fullmatch(commit):
            return find(repository, commit)
        case ["add", folder]:
            return add(folder)
        case ["check"]:
            return check()
    print(__doc__, file=sys.stderr)
    return True


if __name__ == "__main__":
    sys.exit(1 if main(sys.argv[1:]) else 0)
