"""Each invocation creates a permanent, self-contained test record in the requested log."""
import json
import os
from pathlib import Path
import subprocess as sp
import sys
import time
from uuid import uuid4

import yaml

OPS = Path(__file__).resolve().parents[1]
PY = [sys.executable, "-B"]
FAKE = PY + [str(OPS / "tests/fake.py")]


def git(work, *args):
    return sp.check_output(["git", "-c", "core.autocrlf=false", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                            *args], cwd=work, text=True).strip()


def save(file, text):
    with file.open("x", encoding="utf-8", newline="\n") as f:
        f.write(text)


def front(h):
    return "---\n" + yaml.safe_dump(h, allow_unicode=True, sort_keys=False) + "---\n"


def make(root, kind="code", budget="30s", smoke=False, work=None):
    folder = root / ("B-" + uuid4().hex[:10])
    folder.mkdir(parents=True)
    if work is None:
        work = folder / "work"
        work.mkdir()
        git(work, "init", "-q")
        save(work / "value.txt", "4\n")
        git(work, "add", "value.txt")
        # A staged tree gives diff a real baseline without making any commits.
        save(work / ".git/fixture-tree", git(work, "write-tree"))
    tree = work / ".git/fixture-tree"
    head = tree.read_text() if tree.is_file() else git(work, "rev-parse", "HEAD")
    h = dict(order=folder.name, type=kind, workdir=work.as_posix(), base=head, budget=budget,
             principles="general", media="transcript" if kind == "extract" else "none", approvals=[], target="isolated",
             follows="none", write_scope=[work.as_posix()])
    body = """## Context
사용자 원문 "작은 가짜 인계본(fixture)"에 대한 로컬 산술 시험. 기준 커밋에 이미 정답 파일이 있다.
## Intent
2 + 2의 값이 한 줄에 4인지 확인한다. 파일은 바꾸지 않는다.
## Input
value.txt
## Output
<!-- 인계본과 재실행 결과 -->
## Done
| ID | 사용자 말 (원문) | 끝 상태 | 확인 방법 |
|---|---|---|---|
| C1 | "작은 가짜 인계본(fixture)" | 2 + 2의 값이 4다 (해석) | cmd: python -B -c "print(open('value.txt').read().strip())" · cwd: . · pass: regex:^4$ |
"""
    if not smoke:
        body += """| C2 | 〃 | 고의 불일치 | cmd: python -B -c "print('wrong')" · cwd: . · pass: literal:right |
| C3 | 〃 | 관측 대기 | user-observed: PC |
"""
    body += "## Limits\n외부 작업과 원본 변경 금지\n## Approvals\n없음\n"
    save(folder / "order.md", front(h) + body)
    if smoke:
        save(folder / "baseline.txt", "git commit: " + head + "\n")
        save(folder / "handin-01.md", front(dict(order=folder.name, handin=1, complete=True, claimed="isolated",
             head=head, criteria={"C1": "pass"}, irreversible=[])) +
             "## Result\n2 + 2 = 4\n## Reading\n로컬 산술 시험\n## Criteria\n"
             "| ID | 판정 | 관측값 | 근거 경로 | 근거 출처 @환경·버전 | 관측 시각 |\n"
             "|---|---|---|---|---|---|\n"
             f"| C1 | pass | 4 | value.txt | 로컬 Git {head} | {time.strftime('%F %T')} |\n"
             "## Review\nfixture 자체 비판 완료, 남은 사항 없음\n## Changes\n없음\n## Deviations\n없음\n## Open\n없음\n")
        (folder / "run_log").mkdir()
        save(folder / "run_log/executor.log", "fixture value.txt\n" + (work/"value.txt").read_text())
    return folder


def fixture_head():
    # Only test processes substitute HEAD, and only for our synthetic repos.
    import common
    real = common.git

    def git_with_tree(work, *args, **kwargs):
        if args in (("rev-parse", "HEAD"), ("rev-parse", "--verify", "HEAD")):
            if work == OPS:
                # A source archive or a checkout before its first commit has no kit HEAD.
                return real(work, *args, check=False) or "uncommitted test kit"
            tree = work / ".git/fixture-tree"
            if tree.is_file():
                return tree.read_text()
        return real(work, *args, **kwargs)

    common.git = git_with_tree


def fake_env(mode, duration=0):
    return dict(os.environ, PYTHONUTF8="1", OPS_EXECUTOR=json.dumps(FAKE + ["exec", mode, str(duration)]),
                OPS_SEAT_CLI=json.dumps(FAKE + ["seat"]))


def roster_section(name):
    path = max((OPS/"policy/roster").glob("????-??-??-*.md"),
               key=lambda p: list(map(int, p.stem.split("-"))))
    return path.read_text(encoding="utf-8").split("### " + name, 1)[1].split("\n### ", 1)[0]


def smoke(folder):
    # Keep the one-attempt rule local to this fixture, including parallel seats.
    import runpy
    from unittest.mock import patch
    sys.path.insert(0, str(OPS/"bin"))
    from seats import Seats
    attempt = Seats.attempt

    def once(self, *args):
        result, message = attempt(self, *args)
        if result is None:
            raise ValueError("single smoke attempt failed")
        return result, message

    with patch.object(Seats, "attempt", once), patch.object(sys, "argv", ["critique", str(folder)]):
        try:
            runpy.run_path(str(OPS/"bin/critique"), run_name="__main__")
        except SystemExit as exc:
            return exc.code


if __name__ == "__main__":
    mode, root = sys.argv[1], Path(sys.argv[2]).resolve()
    if mode == "smoke":
        assert "OPS_SEAT_CLI" not in os.environ and "OPS_EXECUTOR" not in os.environ
        folder = make(root, smoke=True)
    elif mode == "dummy":
        seconds = int(sys.argv[3])
        folder = make(root, budget=str(seconds+90)+"s", work=Path(sys.argv[4]).resolve() if len(sys.argv)>4 else None)
        cmd, env = "launch", fake_env("hold", seconds)
    else:
        raise ValueError(mode)
    print(folder, flush=True)
    start = time.monotonic()
    if mode == "smoke":
        rc = smoke(folder)
    else:
        p = sp.Popen(FAKE + ["launch", str(OPS / "bin" / cmd), str(folder)], env=env)
        print(f"Windows PID {p.pid}", flush=True)
        rc = p.wait()
    print(f"exit {rc}, elapsed {time.monotonic()-start:.2f}s")
    sys.exit(rc)
