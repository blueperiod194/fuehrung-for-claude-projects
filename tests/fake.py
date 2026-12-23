"""Local replacement for either the executor or a roster CLI. No model calls."""
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import time

import yaml


def save(name, text):
    Path(name).write_text(text, encoding="utf-8")


def executor(mode, duration="0"):
    prompt = sys.stdin.read()
    folder = Path(prompt.split("\nOrder folder: ")[1].splitlines()[0])
    save(folder / "run_log/prompt.txt", prompt)
    h = yaml.safe_load((folder / "order.md").read_text(encoding="utf-8").split("---")[1])
    if mode == "malformed":
        print(mode, flush=True)
        save(folder / "answer.md", "missing header")
        return 0
    if mode == "tree":
        child = subprocess.Popen([sys.executable, "-B", "-c", "import time;time.sleep(10000)"])
        save("child.pid", str(child.pid))
    print(mode, duration, flush=True)
    time.sleep(float(duration))
    if mode in ("tree", "nothing"):
        return 7
    data = {"order": h["order"]}
    if mode in ("handin", "abnormal", "missing-row", "unfinished", "no-review", "rework"):
        n = 2 if mode == "rework" else 1
        name = f"handin-{n:02}.md"
        data.update(handin=n, complete=mode != "unfinished", claimed="isolated", head=h["base"], irreversible=[],
                    criteria={"C1": "pass", "C2": "pass", "C3": "unverified"})
        if mode == "missing-row":
            data["criteria"].pop("C3")
    elif mode == "partial":
        save(folder / "handin-01.md", "---\norder: x\n---\n")
        return 0
    elif mode in ("hold", "lookup-hold"):
        data.update(hold=1, reason="approval", safe=True)
        name = "answer.md" if mode == "lookup-hold" else "hold-01.md"
    elif mode == "extract":
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bin"))
        from common import Order
        from media import extract_source
        order = Order(folder)
        selected = extract_source(order)
        if selected is None:
            return order.hold("ambiguity", "추출할 출처 하나가 필요합니다.")
        source = str(selected) if isinstance(selected, Path) else f"https://youtu.be/{selected}"
        source = os.environ.get("FAKE_SOURCE", source)
        data.update(type="extract", media=h["media"], source=source)
        save(folder / "extract.md", "---\n" + yaml.safe_dump(data) +
             "---\n## Content\n[00:00] fixture\n## Gaps\n없음\n")
        return 0
    else:
        data.update(type=mode)
        name = "answer.md"
    body = "## Result\nfixture\n"
    if "handin" in data and mode != "no-review":
        body += "## Review\nfixture 검토 및 비판 완료. 남은 사항 없음.\n"
    if mode == "rework":
        body += "## Responses\nfixture fixed\n"
    save(folder / name, "---\n" + yaml.safe_dump(data) + "---\n" + body)
    return 9 if mode == "abnormal" else 0


def cli(tool, *args):
    brief = Path("brief.md").read_text(encoding="utf-8")
    case = os.environ.get("FAKE_B")
    identity = os.environ.get("FAKE_IDENTITY")
    assert Path(".git").is_dir()
    assert not any(k.upper().startswith(("CLAUDE", "ANTHROPIC")) for k in os.environ)
    from fixture import roster_section
    key = {"claude":"O", "codex":"X", "agy":"G"}[tool]
    line = roster_section("Critic " + key).split("cli: " + chr(96))[1].split(chr(96))[0]
    expected = [s.replace("<seat>", str(Path.cwd())).replace("<inputs>", str(Path.cwd()/"inputs"))
                for s in shlex.split(line.removesuffix(" < brief.md"))]
    if key == "G":
        expected[-1] = ("--print=Use only the built-in file reader. Never use Bash, shell commands, or write tools. "
                        "Read brief.md and follow it using only the listed or cited inputs/ files. "
                        "Report unreadable files as not opened. Return JSON directly.")
    assert [tool, *args] == expected, ([tool, *args], expected)
    if tool != "agy":
        assert sys.stdin.buffer.read() == Path("brief.md").read_bytes()
    # Capture the exact received argument vector privately via the parent's stderr log.
    print(json.dumps([tool, *args]), file=sys.stderr)
    if key == "G" and os.environ.get("FAKE_DENIED"):
        print(json.dumps(dict(response="", denied_actions=[dict(action="command", display_name="Bash")])))
        return 0
    assert "Zero findings is a valid result." in brief
    if Path("inputs/order.md").is_file():
        from fixture import OPS
        policy = OPS / "policy"
        source = (policy / "instructions_v6_4.md").read_bytes()
        fence = source.split(b"**Burden of proof**", 1)[1].split(b"\n", 1)[1].split(b"- Grades:", 1)[0]
        raw = Path("brief.md").read_bytes()
        assert fence in raw and b'goes to "follow-up", not B.' in fence
        assert re.search(rb"Design rule .*?observed failure shows the need\.", source)[0] in raw
        assert re.search(rb"(?m)^- Grades: .*", source)[0] in raw
        order = Path("inputs/order.md").read_text(encoding="utf-8")
        info = yaml.safe_load(order.split("---", 2)[1])
        name = info["principles"]
        if info["type"] != "release":
            assert key == ("X" if info["type"] == "feedback" else "O")
        if key == "O":
            assert "opus" in args[args.index("--model")+1]
        if name == "none":
            assert "프로젝트 원칙" not in brief and "## 8. Project critique principles" not in brief
        else:
            assert (policy / "principles" / (name + ".md")).read_bytes() in raw
        if Path("inputs/material.json").exists():
            import hashlib
            for file, entry in json.loads(Path("inputs/material.json").read_text(encoding="utf-8")).items():
                assert hashlib.sha256((Path("inputs") / file).read_bytes()).hexdigest() == entry["sha256"]
    if key == "O" and os.environ.get("FAKE_QUOTA"):
        print("quota exceeded", file=sys.stderr)
        return 1
    if key == "O" and Path("inputs/order.md").exists():
        assert Path("inputs/checks.json").is_file() and "checks.json" in brief
        assert list(Path("inputs").glob("handin-*.md"))
    value = dict(tools="read", checked="input", files={}, findings=[])
    if identity:
        value.update(checked="As the O reviewer, I checked the file.", author="private byline")
    for name, check in json.loads(Path("inputs/checks.json").read_text(encoding="utf-8")).items():
        if check.get("pending") == "critic":
            value["files"][name] = dict(result="not opened", opened="")
    if case and (tool == "claude" or Path("inputs/material.json").exists() or case == "duplicate"):
        for grade in "BMN":
            value["findings"].append(dict(grade=grade, location="C1.log:1", fault="As the O reviewer, I see a mismatch." if identity else "fixture",
                                          evidence=identity or "C1.log:1", likelihood="rare", harm="test",
                                          작성자="private byline", seat=key, 모델="private byline", 서명="private byline",
                                          fix="test", blocks=0, confirm="read"))
            if grade == "M":
                value["findings"][-1]["category"] = "follow-up"
            if grade == "B" and "FAKE_B_CATEGORY" in os.environ:
                value["findings"][-1]["category"] = os.environ["FAKE_B_CATEGORY"]
    if tool == "codex":
        save(args[args.index("-o")+1], json.dumps(value))
    else:
        print(json.dumps(dict(session_id="fake", result=json.dumps(value))))
    return 0


def media(tool, *args):
    from fixture import front, OPS
    order = yaml.safe_load(Path("order.md").read_text(encoding="utf-8").split("---", 2)[1])
    kind = order["media"]
    source = Path(order["workdir"]) / "원본 파일.mp4"
    if tool == "ffprobe":
        assert Path(args[-1]) == source
        print("5.0")
    elif tool == "ffmpeg":
        assert Path(args[args.index("-i")+1]) == source and args[-1] == "pipe:1"
        sys.stdout.buffer.write(("image " + args[args.index("-ss")+1]).encode())
    elif tool == "yt-dlp":
        assert args[-2] == "-"
        sys.stdout.buffer.write(b"video")
    elif Path(tool) == OPS.parent/"whisper_env/Scripts/python.exe":
        assert "whisper.load_model" in args[-2] and Path(args[-1]) == source
        print("[00:00] 원문")
    elif tool in ("codex", "agy"):
        if tool == "codex":
            assert args[0] == "exec" and args[args.index("-s")+1] == "read-only"
            assert Path(args[args.index("-C")+1]) == Path.cwd()
            assert "approval_policy=never" in args and "windows.sandbox=unelevated" in args and "-o" not in args
            roster = max((OPS/"policy/roster").glob("????-??-??-*.md"),
                         key=lambda p: list(map(int,p.stem.split("-"))))
            model, effort = re.search(r"(?m)^extractor_av: (\S+) (\S+)", roster.read_text(encoding="utf-8")).groups()
            assert args[args.index("-m")+1] == model and "model_reasoning_effort="+effort in args
            prompt = sys.stdin.read()
            assert f", source {source.as_posix()}.\n" in prompt
            words = Path(re.search(r"Read only (\w+\.txt)", prompt)[1])
            assert words.read_text(encoding="utf-8").strip() == "[00:00] 원문"
            frames = [Path(args[i+1]).read_bytes() for i, s in enumerate(args) if s == "-i"]
            assert frames == ([b"image 0.0", b"image 2.0", b"image 4.0"] if kind == "frames" else [])
        else:
            assert kind == "video" and args[args.index("--mode")+1] == "plan"
            assert Path(re.search(r"(\w+\.media)", args[-1])[1]).read_bytes() == b"video"
            source = re.search(r", source (https://\S+)\.\n", args[-1])[1]
        text = front(dict(order=order["order"], type="extract", media=kind, source=str(source))) + (
            "## Content\n[00:00] 원문\n## Gaps\n없음\n")
        print(text if tool == "codex" else json.dumps(dict(result=text)), end="")
    else:
        raise AssertionError(tool)


if __name__ == "__main__":
    if sys.argv[1] == "media":
        sys.exit(media(*sys.argv[2:]))
    if sys.argv[1] == "launch":
        import runpy
        sys.argv = sys.argv[2:]
        sys.path.insert(0, str(Path(sys.argv[0]).parent))
        import common
        from fixture import fixture_head
        fixture_head()
        executable = common.executable
        def fake_version(args):
            if args[1:] == ["--version"]:
                prefix = "codex-cli " if args[0] == "codex" else ""
                return [sys.executable, "-B", "-c", f"print('{prefix}0.0.1 fixture')"]
            return executable(args)
        common.executable = fake_version
        runpy.run_path(sys.argv[0], run_name="__main__")
    sys.exit((executor if sys.argv[1] == "exec" else cli)(*sys.argv[2:]))
