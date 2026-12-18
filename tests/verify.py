"""Verify a hand-in against the pre-commit worktree, excluding its order records."""
import argparse
import hashlib
from pathlib import Path
import subprocess

import yaml


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("handin", type=Path)
parser.add_argument("--start-status", type=Path)
parser.add_argument("--ignore", action="append", default=[], metavar="PREFIX")
args = parser.parse_args()
handin = args.handin.resolve()
folder = handin.parent.relative_to(root)
if len(folder.parts) != 2 or folder.parts[0] != "orders":
    raise SystemExit("expected orders/<order>/handin-NN.md")
header = yaml.safe_load(handin.read_text(encoding="utf-8-sig").split("---", 2)[1])
manifest = handin.with_name("files.sha256" if header["handin"] == 1 else f'files-{header["handin"]:02}.sha256')
if header["order"] != folder.name or header["head"] != digest(manifest):
    raise SystemExit("order or head mismatch")
status = subprocess.check_output(
    ["git", "status", "--porcelain", "-u", "-z", "--no-renames", "--", ".",
     ":(exclude)" + folder.as_posix()], cwd=root)
entries = [row.decode("utf-8") for row in status.split(b"\0") if row]
ignored = tuple(args.ignore)
def included(name):
    return name.startswith(("bin/", "tests/")) or not name.startswith(ignored)

changed = {s[3:] for s in entries if included(s[3:])}
if ignored:
    print("Excluded", len(entries) - len(changed), "entries under", *ignored)
seen = set()
for line in manifest.read_text(encoding="utf-8").splitlines():
    name, expected = line.rsplit(" ", 1)
    path = root / name
    if (name not in changed or name in seen or not name.startswith(("bin/", "tests/"))
            or path.resolve() != path or digest(path) != expected):
        raise SystemExit("unexpected file or digest " + name)
    seen.add(name)
    print("OK", name, expected)
if args.start_status:
    # Supplemental comparison only. The default still tests the entire git status.
    previous = args.start_status.read_text(encoding="utf-8-sig").splitlines()
    outside = {s for s in previous if included(s[3:]) and not s[3:].startswith(("bin/", "tests/"))}
    now = {s for s in entries if s[3:] in changed - seen}
    if outside != now:
        raise SystemExit(f"outside status differs from start: {sorted(outside ^ now)}")
    print(f"Supplemental comparison: {len(outside)} pre-existing status entries unchanged")
    changed -= {s[3:] for s in outside}
if not seen or seen != changed:
    raise SystemExit(f"unlisted changes: {sorted(changed - seen)}")
print(f"OK {len(seen)} files, git status --porcelain -u, head {header['head']}")
