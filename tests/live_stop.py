"""Windows live regression with an exited middle process and inherited I/O."""
import json
from pathlib import Path
import re
import subprocess as sp
import sys
import time

import psutil
import yaml
from fixture import OPS, PY, FAKE, fake_env, make, save


def tree(role):
    proc = psutil.Process()
    save(Path(role + ".json"), json.dumps([proc.pid, proc.create_time()]))
    if role != "leaf":
        # No communicate/wait by the intermediate process. The leaf inherits stdio.
        sp.Popen(PY + [str(Path(__file__).resolve()), "mid" if role == "root" else "leaf"],
                 close_fds=False)
    if role != "mid":
        time.sleep(135)


def background(folder, env):
    return sp.Popen(FAKE + ["launch", str(OPS/"bin/launch"), str(folder)], cwd=OPS, env=env,
                    stdin=sp.DEVNULL, creationflags=sp.CREATE_NO_WINDOW)


def records(folder):
    return [json.loads(line) for line in (folder/"run_log/launch.jsonl").read_text(
            encoding="utf-8").splitlines()]


def stop(folder, event):
    return sp.run(PY + [str(OPS/"bin/winrun.py"), str(folder), str(event["pid"]),
                        event["created"]], timeout=10, capture_output=True)


def readme_stop(folder):
    guide = (OPS/"bin/README.md").read_text(encoding="utf-8").split("## 중지와 재개\n")[1].split("\n## ")[0]
    inspect, terminate = re.findall(r"\x60{3}powershell\n(.*?)\x60{3}", guide, re.S)
    assert inspect.startswith("$d = 'orders/B-YYMMDD-NN'\n")
    script = inspect.replace("'orders/B-YYMMDD-NN'", "$env:TEST_ORDER") + terminate + "exit $LASTEXITCODE"
    return sp.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
                  cwd=OPS, env=fake_env("nothing") | {"TEST_ORDER": str(folder)},
                  timeout=15, capture_output=True)


def live(pair):
    pid, stamp = pair
    try:
        process = psutil.Process(pid)
        if process.create_time() == stamp and process.is_running():
            return process
    except psutil.NoSuchProcess:
        pass


def check(mode, root, budget=60):
    assert mode in ("budget", "external")
    folder = make(root, budget=f"{budget}s")
    print(folder, flush=True)
    env = fake_env("nothing")
    env["OPS_EXECUTOR"] = json.dumps(PY + [str(Path(__file__).resolve()), "root"])
    p = background(folder, env)
    paths = [folder/"work"/(role + ".json") for role in ["root", "mid", "leaf"]]
    pairs = []
    try:
        until = time.monotonic() + 20
        while time.monotonic() < until and p.poll() is None:
            if all(f.exists() and f.stat().st_size for f in paths):
                pairs = [json.loads(f.read_text()) for f in paths]
                if not live(pairs[1]):
                    break
            time.sleep(.04)
        assert len(pairs) == 3 and live(pairs[0]) and not live(pairs[1]) and live(pairs[2]), pairs
        event, start = records(folder)
        assert event["pid"] == p.pid and event["created"] and start["override"]
        print(event, "root/mid/leaf", pairs, "mid exited", flush=True)
        hold = folder/"hold-01.md"
        if mode == "external":
            receipt = readme_stop(folder)
            assert receipt.returncode == 0, receipt.stderr
            assert event["created"].encode() in receipt.stdout
            print("README PowerShell stop", receipt.returncode, flush=True)
            assert p.wait(5) == 130 and not hold.exists()
            assert records(folder)[-1]["event"] == "external-stop"
        else:
            due = start["start"] + budget
            assert p.wait(max(0, due + 10 - time.time())) == 3
            text = hold.read_text(encoding="utf-8")
            fields = yaml.safe_load(text.split("---")[1])
            lag = hold.stat().st_mtime - due
            print(f"hold={hold.stat().st_mtime}, budget={budget}s, lag={lag:.3f}s, exit=3")
            assert 0 <= lag <= 10 and fields["reason"] == "budget" and fields["safe"] == "unknown"
            assert all(f.name in text for f in paths)
    finally:
        if p.poll() is None:
            p.kill()
            p.wait(5)
        pairs = [json.loads(f.read_text()) for f in paths if f.is_file() and f.stat().st_size]
        until = time.monotonic() + 2
        while time.monotonic() < until and any(map(live, pairs)):
            time.sleep(.05)
        remaining = list(filter(None, map(live, pairs)))
        print("launch exit", p.returncode, "remaining", [proc.pid for proc in remaining])
        for proc in remaining:
            try:
                proc.kill()  # psutil verifies identity again
                proc.wait(5)
            except psutil.NoSuchProcess:
                pass
        if remaining:
            raise AssertionError("survivors required cleanup")


if __name__ == "__main__":
    if sys.argv[1] in ("root", "mid", "leaf"):
        tree(sys.argv[1])
    else:
        check(sys.argv[1], Path(sys.argv[2]).resolve())
