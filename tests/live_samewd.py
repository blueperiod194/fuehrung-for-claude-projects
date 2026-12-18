"""Exercise the workdir guard through the public launch and stop commands."""
from pathlib import Path
import json
import sys
import time

from fixture import fake_env, make
from live_stop import background, records, stop


def check(root):
    first = make(root, "lookup")
    other = make(root, "lookup", work=first/"work")
    print(first, other, flush=True)
    p = background(first, fake_env("lookup", 5))
    try:
        time.sleep(2)
        second = background(other, fake_env("lookup"))
        assert second.wait(10) == 6 and p.poll() is None
        assert records(other)[-1]["event"] == "busy"
        assert not (other/"baseline.txt").exists() and not (other/"run_log/executor.log").exists()
        assert p.wait(20) == 0 and (first/"answer.md").is_file()
        print("second busy at +2s, first exit 0")
    finally:
        if p.poll() is None:
            p.kill()
            p.wait(5)
    # A real forced exit leaves a launch record behind.
    stale = background(other, fake_env("lookup", 60))
    try:
        until = time.monotonic() + 20
        while not (other/"run_log/prompt.txt").exists() and time.monotonic() < until:
            time.sleep(.05)
        event = next(r for r in records(other) if r["event"] == "launch")
        assert event["pid"] == stale.pid
        wrong = dict(event, created=records(first)[0]["created"])
        assert wrong["created"] != event["created"]
        with (other/"run_log/launch.jsonl").open("a", encoding="utf-8") as log:
            log.write(json.dumps(wrong) + "\n")
        refused = stop(other, wrong)
        assert refused.returncode != 0 and b"PID reused" in refused.stderr and stale.poll() is None
    finally:
        if stale.poll() is None:
            stale.kill()
            stale.wait(5)
    retry = background(other, fake_env("lookup"))
    assert retry.wait(20) == 0 and (other/"answer.md").is_file()
    print("wrong creation time rejected, stale record ignored, retry exit 0")


if __name__ == "__main__":
    check(Path(sys.argv[1]).resolve())
