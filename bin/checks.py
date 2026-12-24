"""Freeze only kit inputs. Never derive check commands from the hand-in."""
import json
import ntpath
from pathlib import Path
import re
import shutil
import shlex

from common import PRIVATE, SHARED, changes, checked_path, effective, git, read, run, save, sha


def fields(row):
    # Accept both inline code around a key and around its entire value.
    if row.count("|") >= 2 and not re.match(r"^`?(cmd|user-observed|file):", row):
        row = row.split("|", 2)[-1].strip()
    # Consume quoted arguments as units, including embedded field separators.
    tokens = re.finditer(r'''(?:^|[·|]\s*)\x60?(cmd|cwd|pass|user-observed|file):\x60?\s*'''
                         r'''|"(?:\\.|[^"\\])*"|'[^']*'|(?<!\S)\x60[^\x60]*\x60''', row)
    keys = [m for m in tokens if m[1]]
    ends = [m.start() for m in keys[1:]] + [len(row)]
    values = {m[1]: row[m.end():end].strip() for m, end in zip(keys, ends)}
    for key in ("cmd", "pass"):
        inline = re.fullmatch(r"\x60([^\x60]+)\x60\s+\(.*\)", values.get(key, ""))
        if inline:
            values[key] = inline[1]
    # A pass condition may quote just the pattern: regex: `...`.
    for key, value in values.items():
        quoted = re.fullmatch(r"((?:regex|literal):\s*)?\x60([^\x60]+)\x60", value)
        if quoted:
            values[key] = (quoted[1] or "") + quoted[2]
        elif value.endswith("\x60") and value.count("\x60") == 1:
            # Entire key/value wrapped together.
            values[key] = value[:-1].rstrip()
    return values


def judge(condition, code, text, *, bash=False):
    if bash and (code in (126, 127) or "fatal error - CreateFileMapping" in text):
        return "unverified"
    exit_code = re.fullmatch(r"(?:(?:exit(?: code)?|종료 코드)\s*[:=]?\s*)?(\d+)(?:\s+\(.*\))?", condition)
    if exit_code:
        ok = int(exit_code[1]) == code
    elif condition in ("출력 없음", "no output"):
        ok = not text.strip() and code in (0, 1)
    elif not condition.strip() or condition.strip() in ("regex:", "literal:", "//"):
        return "unverified"
    elif condition.startswith("regex:"):
        ok = re.search(condition[6:].strip(), text, re.M) is not None
    elif condition.startswith("/") and condition.endswith("/"):
        ok = re.search(condition[1:-1], text, re.M) is not None
    else:
        literal = condition.removeprefix("literal:").strip()
        if literal[:1] in ('"', "'") and literal.endswith(literal[0]):
            literal = literal[1:-1]
        if not literal.strip():
            return "unverified"
        ok = literal in text
    return "pass" if ok else "fail"


def check_command(cmd):
    shell = ["bash", "--noprofile", "--norc", "-c", cmd]
    # Operators are literal inside quotes. Double quotes still allow expansion.
    parts = re.split(r"""("(?:\\.|[^"\\])*"|'[^']*')""", cmd)
    for i, part in enumerate(parts):
        if i % 2:
            if part.startswith('"') and re.search(r"[$\x60]", part):
                return shell
        elif re.search(r"[|&;<>$\x60*?\n]", part):
            return shell
        else:
            # Protect unquoted Windows path separators from POSIX shlex.
            parts[i] = part.replace("\\", "\\\\")
    argv = shlex.split("".join(parts))
    if argv and ntpath.basename(argv[0]).lower().removesuffix(".exe") in ("git", "python", "python3", "node"):
        return argv
    return shell


def rerun(order, hand, inputs):
    results = {}
    for name, row in order.checks.items():
        parts = fields(row)
        if order.kind == "act" and "cmd" not in parts:
            continue
        claimed = hand["criteria"].get(name) if hand else None
        item = dict(check=parts, claimed=claimed, result="unverified")
        if "cmd" in parts:
            path = inputs / f"{name}.log"
            cwd = parts.get("cwd", ".").strip('"')
            work = order.work if cwd == order.work.name else order.work / cwd
            order.recheck()
            try:
                argv = check_command(parts["cmd"])
                with path.open("xb") as log:
                    code = run(argv, work, "", order.budget, log)
                item["exit"] = code
                text = path.read_text(encoding="utf-8-sig", errors="replace")
                item["result"] = judge(parts.get("pass", ""), code, text, bash=argv[0] == "bash")
            except (OSError, TimeoutError, re.error, ValueError) as exc:
                item["error"] = str(exc)
        if "user-observed" in parts:
            item["pending"] = "verdict"
        if "file" in parts and order.kind != "act":
            item["pending"] = "critic" if order.reviewed else "executor"
            path = (order.work / parts["file"].strip('"')).resolve()
            if (order.reviewed and order.kind != "feedback" and path.is_relative_to(order.work) and not path.is_relative_to(SHARED)
                    and not PRIVATE.intersection(p.lower() for p in path.parts) and path.is_file()
                    and path.name.lower() not in {"agents.md", "claude.md"}):
                dest = inputs / f"{name}-{path.name}"
                shutil.copyfile(path, dest)
                item["input"] = dest.name
        item["mismatch"] = (hand is not None and item.get("pending") != "executor"
                            and item["result"] != claimed)
        results[name] = item
    save(inputs / "checks.json", json.dumps(results, ensure_ascii=False, indent=2) + "\n")
    return results


def include_new_files(order, inputs):
    # Git diff omits new, unstaged code. Only include local files in named output paths.
    if order.kind != "code" or not read(inputs / "baseline.txt").startswith("git commit: "):
        return
    root = Path(git(order.work, "rev-parse", "--show-toplevel")).resolve()
    scopes = [p.resolve() for p in map(Path, order.h["write_scope"])
              if p.resolve().is_relative_to(root) and not p.resolve().is_relative_to(SHARED)
              and not order.folder.is_relative_to(p.resolve())]
    if not scopes:
        return
    paths = git(root, "--literal-pathspecs", "ls-files", "-z", "--others", "--exclude-standard",
                "--", *(str(p.relative_to(root)) for p in scopes))
    index = {}
    for name in filter(None, paths.split("\0")):
        path = root / name
        if (any(s.lower() in PRIVATE or s.startswith(".") for s in Path(name).parts)
                or path.resolve() != path or not path.is_file()
                or path.name.lower() in ("agents.md", "claude.md", "credentials", "id_rsa")
                or path.suffix.lower() in {".env", ".key", ".pem", ".pfx", ".p12"}
                or path.stem.lower() in {"credentials", "secrets", "token", "tokens", "auth"}):
            continue
        target = inputs / f"new-{len(index)+1:04}{path.suffix}"
        shutil.copyfile(path, target)
        index[target.name] = name
    if index:
        save(inputs / "untracked.json", json.dumps(index, ensure_ascii=False, indent=2) + "\n")


def feedback_files(order):
    files = []
    for line in effective(order.texts, "Input").splitlines():
        item = line.strip().removeprefix("- ").strip()
        if not item or item.startswith("확정(재론 금지):"):
            continue
        m = re.fullmatch(r'(.+?)[\s·|+]+(?:sha256\s*[:=]?\s*)?["\x60]?([0-9a-f]{64})["\x60]?', item, re.I)
        if not m:
            raise ValueError("feedback Input requires path + sha256: " + item)
        path = checked_path(order.work / m[1].strip('"\x60'))
        if path.is_relative_to(SHARED):
            raise ValueError("company original requires in-place access outside isolated seats")
        if not path.is_file() or sha(path) != m[2].lower():
            raise ValueError(f"feedback Input hash mismatch: {path}")
        files.append((path, m[2].lower()))
    if not files:
        raise ValueError("missing feedback Input")
    return files


def freeze(order, handin, directory):
    order.recheck()
    inputs = directory / "inputs"
    inputs.mkdir()
    for file in order.files:
        shutil.copyfile(file, inputs / file.name)
    if order.kind == "feedback":
        index = {}
        for i, (source, digest) in enumerate(feedback_files(order), 1):
            dest = inputs / f"material-{i:03}-{source.name}"
            shutil.copyfile(source, dest)
            if sha(dest) != digest:
                raise ValueError(f"feedback copy hash mismatch: {source}")
            index[dest.name] = dict(path=source.as_posix(), sha256=digest)
        save(inputs / "material.json", json.dumps(index, ensure_ascii=False, indent=2) + "\n")
        h = None
    else:
        path, h = handin
        for file in (path, order.folder / "baseline.txt"):
            shutil.copyfile(file, inputs / file.name)
        save(inputs / "changes.txt", changes(order))
        include_new_files(order, inputs)
        log = order.log / "executor.log"
        if log.is_file():
            shutil.copyfile(log, inputs / "executor-reference-only.log")
    results = rerun(order, h, inputs)
    save(directory / "inputs.txt", "".join(f"{p.name} {sha(p)}\n" for p in sorted(inputs.iterdir())))
    return inputs, results
