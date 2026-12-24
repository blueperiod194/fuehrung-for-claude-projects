"""Order kit v6.6. Plain files are the interface between launch and critique."""
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess as sp
import sys

from winrun import communicate
import yaml

OPS = Path(__file__).resolve().parents[1]
POLICY = OPS / "policy"
PRIVATE = {"_key", "_own"}
# Example paths. Match the local values in §3 and policy/AGENTS.md before live use.
SHARED = Path("C:/Example/Shared")
AX = SHARED / "Organization/AX"


def read(path):
    return path.read_text(encoding="utf-8-sig")


def save(path, data, mode="x"):
    with path.open(mode, encoding="utf-8", newline="\n") as f:
        f.write(data)


def dump(obj):
    return json.dumps(obj, ensure_ascii=False)


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def header(text):
    m = re.match(r"---[ \t]*\r?\n(.*?)^---[ \t]*\r?$", text, re.S | re.M)
    if not m:
        raise ValueError("missing YAML header")
    data = yaml.safe_load(m[1])
    if not isinstance(data, dict) or not isinstance(data.get("order"), str) or not data["order"]:
        raise ValueError("invalid header")
    def check_keys(node):
        if isinstance(node, yaml.MappingNode):
            keys = [key.value for key, _ in node.value]
            if len(set(keys)) != len(keys):
                raise ValueError("duplicate YAML key")
            for _, child in node.value:
                check_keys(child)
    check_keys(yaml.compose(m[1], Loader=yaml.SafeLoader))
    return data


def numbered(folder, stem, suffix=".md"):
    found = {}
    for p in folder.glob(f"{stem}-*{suffix}"):
        m = re.fullmatch(fr"{stem}-(\d+){re.escape(suffix)}", p.name)
        if m:
            n = int(m[1])
            if n in found:
                raise ValueError("duplicate number")
            found[n] = p
    return dict(sorted(found.items()))


def section(text, title):
    m = re.search(rf"^## {title}[ \t]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    return m[1] if m else ""


def effective(parts, title):
    for text in reversed(parts):
        if re.search(rf"^## {title}[ \t]*$", text, re.M):
            return section(text, title)
    return ""


def rows(parts, title, prefix):
    active, used = {}, set()
    for text in parts:
        for line in section(text, title).splitlines():
            m = re.match(rf"^\s*(?:\||-\s*(추가|철회))?\s*({prefix}\d+)\s*(?:\|(.*)|$)", line)
            if not m:
                continue
            op, name, cells = m.groups()
            if op == "철회":
                del active[name]
            elif name in used or not cells:
                raise ValueError("invalid row " + name)
            else:
                active[name] = cells.strip().rstrip("|").strip()
                used.add(name)
    return active


def seconds(value):
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(s|m|min|h)", value)
    if not m or float(m[1]) <= 0:
        raise ValueError("invalid duration")
    return float(m[1]) * {"s": 1, "m": 60, "min": 60, "h": 3600}[m[2]]


def checked_path(path, write=False):
    if not path.is_absolute():
        raise ValueError(f"absolute path required: {path}")
    p = path.resolve()
    if write and p.is_relative_to(SHARED) and not p.is_relative_to(AX):
        raise ValueError("outside AX")
    if PRIVATE.intersection(s.lower() for s in p.parts):
        raise ValueError("private path")
    return p


def writable(path):
    return checked_path(path, write=True)


class Order:
    def __init__(self, folder):
        self.folder = folder
        self.files = [folder / "order.md", *numbered(folder, "amend").values()]
        self.texts = list(map(read, self.files))
        self.h = h = header(self.texts[0])
        self.stopped = False
        for file, text in zip(self.files[1:], self.texts[1:]):
            a = header(text)
            changes = a.get("set") or {}
            if (a["order"] != h["order"] or a["amend"] != int(file.stem.split("-")[-1])
                    or set(changes) - {"budget", "target", "review", "approvals", "write_scope"}):
                raise ValueError("invalid amendment " + file.name)
            h.update(changes)
            self.stopped = a.get("stop", self.stopped)
            if type(self.stopped) is not bool:
                raise ValueError("invalid stop")
        self.kind = h["type"]
        self.work = checked_path(Path(h["workdir"]), write=self.kind in ("code", "doc"))
        self.budget = seconds(h["budget"])
        if (self.kind not in "code doc lookup pc cad release act extract feedback".split()
                or h["target"] not in ("none", "prod", "device", "isolated", "candidate")
                or not self.work.is_dir() or not isinstance(h["write_scope"], list)
                or not isinstance(h["base"], str) or not isinstance(h["approvals"], list)):
            raise ValueError("invalid order type, workdir, scope, base or approvals")
        for path in h["write_scope"]:
            writable(Path(path))
        review = h.get("review")
        if "review" in h and review not in (("none", "loop", "skip") if self.kind == "release" else ("none", "loop")):
            raise ValueError("invalid review")
        self.loop = review == "loop"
        # A release keeps its gate unless it says skip. Orders issued before v6.6
        # have no key and keep their one final review.
        self.reviewed = (review != "skip" if self.kind == "release"
                         else self.kind == "feedback" or review is None)
        self.checks = rows(self.texts, "Done", "[A-Z]+")
        self.approvals = rows(self.texts, "Approvals", "A")
        self.log = folder / "run_log"

    def recheck(self):
        current = Order(self.folder)
        if current.stopped or current.texts != self.texts:
            raise ValueError("stop or amendment")

    def prompt(self):
        return "\n\n".join([read(POLICY / "AGENTS.md"), f"Order folder: {self.folder}", *self.texts])

    def handin(self, after=0, *, fresh=False):
        files = numbered(self.folder, "handin")
        n = max(files, default=0)
        if n <= after:
            return None
        text = read(files[n])
        h = header(text)
        # Only later amendments can excuse a missing addition or a retired ID.
        expected = set(self.checks)
        if not fresh:
            stamp = files[n].stat().st_mtime_ns
            prior = [self.texts[0], *(text for p, text in zip(self.files[1:], self.texts[1:])
                                      if p.stat().st_mtime_ns <= stamp)]
            expected = set(rows(prior, "Done", "[A-Z]+"))
        if (h["order"] != self.h["order"] or type(h["handin"]) is not int or h["handin"] != n
                or h["claimed"] not in "prod device isolated candidate unverified hold".split()
                or not isinstance(h["head"], str) or not h["head"]
                or not isinstance(h["irreversible"], list) or not isinstance(h["criteria"], dict)
                or set(h["criteria"]) not in (expected, set(self.checks))
                or not set(h["criteria"].values()) <= {"pass", "fail", "unverified"}):
            raise ValueError("incomplete hand-in")
        return files[n], h

    def completed(self, handin):
        """A claim about readiness is distinct from the evidence status."""
        path, h = handin
        if self.kind == "act":
            return True
        review = section(read(path), "Review").strip()
        if (h.get("complete") is not True or h["claimed"] == "hold"
                or "fail" in h["criteria"].values() or not review
                or review == section(read(POLICY / "templates/handin.md"), "Review").strip()):
            return False
        loop = self.folder / "loop.md"
        if self.loop and not (loop.is_file() and read(loop).strip()):
            return False
        stamp = path.stat().st_mtime_ns
        if any(p.stat().st_mtime_ns > stamp for p in (*self.files, *numbered(self.folder, "hold").values())):
            return False
        return set(h["criteria"]) == set(self.checks)

    def hold(self, reason, state):
        n = max(numbered(self.folder, "hold"), default=0) + 1
        fields = dict(order=self.h["order"], hold=n, reason=reason,
                      safe="unknown" if reason == "budget" else True)
        template = read(POLICY / "templates/hold.md")
        body = template.split("---", 2)[2].strip().splitlines()
        headings = [s for s in body if s.startswith("## ")]
        save(self.folder / f"hold-{n:02}.md",
             "---\n" + yaml.safe_dump(fields, sort_keys=False) + "---\n"
             + f"{headings[0]}\n{reason} 사유를 확인한 뒤 다시 시작할까요?\n"
             + f"{headings[1]}\n| | 내용 | 결과·비용 |\n|---|---|---|\n"
             + f"| A (권고) | 원인 확인 후 재개 | 기존 변경 유지 |\n"
             + f"{headings[2]}\n{state}\n")
        return 3


class Roster:
    def __init__(self):
        self.path = max((POLICY / "roster").glob("????-??-??-*.md"),
                        key=lambda p: tuple(map(int, p.stem.split("-"))))
        self.text = read(self.path)
        self.executor = re.search(r"^executor: (\S+) (\S+)", self.text, re.M).groups()
        lookup = re.search(r"^executor_lookup: (\S+) (\S+)", self.text, re.M)
        self.executor_lookup = lookup.groups() if lookup else self.executor
        self.extractor = re.search(r"^extractor: (\S+)", self.text, re.M)[1]
        self.extractor_av = re.search(r"^extractor_av: (\S+) (\S+)", self.text, re.M).groups()
        self.sections = {s.splitlines()[0].split(" (")[0]: s for s in self.text.split("\n### ")[1:]}

    def seat(self, key):
        return self.sections[{"extract": "Extractor"}.get(key, "Critic " + key)]

    def timing(self, key):
        m = re.search(r"timeout (\d+ \w+) · retry after (\d+ \w+) · wait cap (\d+ \w+)",
                      self.seat(key) + "\n" + self.text)
        return tuple(map(seconds, m.groups()))

    def command(self, key, seat):
        if key == "extract_av":
            args = self.command("X", seat)
            model, effort = self.extractor_av
            args = args[:args.index("-o")]  # stdout, frame arguments and stdin supplied by media
            args[args.index("-m")+1] = model
            args[args.index("-m")+3] = "model_reasoning_effort=" + effort
            return args
        section_text = self.seat(key)
        line = re.search(r"- cli: \x60([^\x60]+)", section_text)[1]
        args = shlex.split(line.removesuffix(" < brief.md"))
        if key == "extract":
            args[args.index("--model")+1] = self.extractor
        return [s.replace("<seat>", str(seat)).replace("<inputs>", str(seat / "inputs"))
                .replace("--print=<read brief.md in the workspace and follow it>",
                         "--print=Use only the built-in file reader. Never use Bash, shell commands, or write tools. "
                         "Read brief.md and follow it using only the listed or cited inputs/ files. "
                         "Report unreadable files as not opened. Return JSON directly.") for s in args]


def env():
    return {k: v for k, v in os.environ.items()
            if not k.upper().startswith(("CLAUDE", "ANTHROPIC"))} | {"PYTHONUTF8": "1"}


def executable(args):
    # npm's Windows shim is a batch script; do not send paths through cmd.exe.
    path = Path(shutil.which(args[0]) or args[0])
    if path.suffix.lower() == ".cmd" and args[0] == "codex":
        return ["node", str(path.parent / "node_modules/@openai/codex/bin/codex.js"), *args[1:]]
    return [str(path), *args[1:]]


def run(args, cwd, prompt, timeout, output, err=sp.STDOUT):
    result = communicate(executable(args), timeout, prompt.encode(), cwd=cwd, env=env(),
                         stdin=sp.PIPE, stdout=output, stderr=err)
    return result if output == sp.PIPE else result[0]


def git(work, *args, check=True):
    result = sp.run(["git", "-c", "core.quotePath=false", *args], cwd=work,
                    capture_output=True, check=check, env=env())
    return result.stdout.decode("utf-8", "replace").rstrip("\n") if not result.returncode else ""


def snapshot(order, roots=None):
    result = {}
    def inaccessible(error):
        raise error

    for root in roots if roots is not None else (order.work, *map(Path, order.h["write_scope"])):
        def record(path):
            s = path.stat()
            result[path.as_posix()] = [s.st_size, s.st_mtime_ns]
        if root.is_file():
            record(root)
            continue
        if not root.exists():
            continue
        for d, dirs, files in root.walk(on_error=inaccessible):
            dirs[:] = [n for n in dirs if n.lower() not in PRIVATE | {".git"}
                       and not (d/n).is_junction() and d/n != order.folder]
            for name in files:
                p = d / name
                if not p.is_symlink():
                    record(p)
    return result


def outside_repo(order):
    top = Path(git(order.work, "rev-parse", "--show-toplevel")).resolve()
    return [p for p in map(Path, order.h["write_scope"]) if not p.resolve().is_relative_to(top)]


def baseline(order):
    path = order.folder / "baseline.txt"
    if not path.exists():
        commit = git(order.work, "rev-parse", "--verify", "HEAD", check=False)
        data = "git commit: " + commit if commit else dump(snapshot(order))
        if commit and (external := outside_repo(order)):
            data += "\nexternal: " + dump(snapshot(order, external))
        save(path, data + "\n")
    data = read(path)
    actual = data.splitlines()[0].removeprefix("git commit: ") if data.startswith("git commit: ") else sha(path)
    return order.h["base"] in ("none", actual)


def changes(order, names=False):
    path = order.folder / "baseline.txt"
    data = read(path)
    if data.startswith("git commit: "):
        commit = data.splitlines()[0].split()[-1]
        if not re.fullmatch("[0-9a-f]{40,64}", commit):
            raise ValueError("baseline commit")
        diff = git(order.work, "diff", *(["--name-status"] if names else []), commit, "--")
        report = f"git diff {commit}\n{diff}\ngit status -u\n" + git(order.work, "status", "-u")
        previous = next((s[10:] for s in data.splitlines() if s.startswith("external: ")), None)
        external = outside_repo(order)
        if previous is None and not external:
            return report
        old, new = json.loads(previous or "{}"), snapshot(order, external)
        report += "\nexternal write_scope\n"
    else:
        report, old, new = "", json.loads(data), snapshot(order)
    # Scope amendments cannot erase observations or prove when a new path appeared.
    scope = header(order.texts[0])["write_scope"]
    for file, text in zip(order.files[1:], order.texts[1:]):
        if file.stat().st_mtime_ns <= path.stat().st_mtime_ns:
            scope = (header(text).get("set") or {}).get("write_scope", scope)
    roots = [order.work, *map(Path, scope)]
    for name in old.keys() - new.keys():
        p = Path(name)
        if p.is_file() and checked_path(p) == p:
            s = p.stat()
            new[name] = [s.st_size, s.st_mtime_ns]
    unknown = {p for p in new.keys() - old.keys() if not any(Path(p).is_relative_to(r) for r in roots)}
    return report + dump({"before": old, "after": new, "unverified": sorted(unknown),
                 "changed": sorted(p for p in (old.keys() | new.keys()) - unknown if old.get(p) != new.get(p))})


def main(action):
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    if action.__name__ == "critique":
        parser.add_argument("--handin-sha")
    opts = parser.parse_args()
    folder = writable(opts.folder.absolute())
    log = folder / "run_log"
    if not folder.is_dir():
        parser.error("order folder not found")
    if not opts.dry_run:
        log.mkdir(exist_ok=True)
    try:
        order = Order(folder)
        if order.stopped:
            raise ValueError("stop in force")
        if action.__name__ == "critique":
            return action(order, Roster(), opts.dry_run, opts.handin_sha)
        return action(order, Roster(), opts.dry_run)
    except Exception as e:
        message = f"{sys.argv[0]} rejected: {type(e).__name__}: {e}\n"
        print(message, file=sys.stderr)
        if not opts.dry_run:
            save(log / "errors.log", message, "a")
        return 2
