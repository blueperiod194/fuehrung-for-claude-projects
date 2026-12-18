"""Windows lifetime and identity for a single launch. No resident supervisor."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess as sp
import sys
import time

import psutil
import win32api
import win32con
import win32event
import win32job
import win32process


def job():
    handle = win32job.CreateJobObject(None, "")
    kind = win32job.JobObjectExtendedLimitInformation
    info = win32job.QueryInformationJobObject(handle, kind)
    info["BasicLimitInformation"]["LimitFlags"] = win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    win32job.SetInformationJobObject(handle, kind, info)
    return handle


def created(handle):
    return win32process.GetProcessTimes(handle)["CreationTime"].isoformat()


def begin(work, record):
    # Both handles are non-inheritable. Windows releases them even on TerminateProcess.
    current = win32api.GetCurrentProcess()
    identity = dict(pid=os.getpid(), created=created(current), workdir=str(work))
    key = hashlib.sha256(os.path.normcase(str(work.resolve())).encode()).hexdigest()
    mutex = win32event.CreateMutex(None, False, "Global\\ops-launch-" + key)
    status = win32event.WaitForSingleObject(mutex, 0)
    if status == win32event.WAIT_TIMEOUT:
        record(event="busy", **identity)
        return False
    if status not in (win32event.WAIT_OBJECT_0, win32event.WAIT_ABANDONED):
        raise OSError("workdir guard unavailable")
    # Joining before spawning anything gives every descendant containment at birth.
    # Keep the sole handle until kernel process teardown, including during critique.
    tree = job()
    win32job.AssignProcessToJobObject(tree, current)
    tree.Detach()
    mutex.Detach()
    record(event="launch", **identity)
    return True


def communicate(args, timeout, data, **kwargs):
    # Separate inner job lets a timeout stop this call while launch writes its hold.
    deadline = time.monotonic() + timeout
    tree = job()
    with sp.Popen(args, creationflags=win32process.CREATE_SUSPENDED, **kwargs) as proc:
        try:
            win32job.AssignProcessToJobObject(tree, int(proc._handle))
            psutil.Process(proc.pid).resume()
        except BaseException:
            proc.kill()
            raise
        # Windows communicate writes stdin synchronously. Close the job BEFORE
        # waiting for the pipe worker, including on Ctrl-C and blocked writes.
        with ThreadPoolExecutor(max_workers=1) as pool:
            try:
                future = pool.submit(proc.communicate, data)
                out, err = future.result(timeout=max(0, deadline - time.monotonic()))
            finally:
                tree.Close()
        return proc.returncode, out, err


def stop(folder, pid, stamp):
    from common import read, save, writable, dump
    folder = writable(folder.absolute())
    log = folder / "run_log/launch.jsonl"
    last = next(json.loads(s) for s in reversed(read(log).splitlines())
                if json.loads(s).get("event") == "launch")
    if (pid, stamp) != (last["pid"], last["created"]):
        raise ValueError("not the recorded launch")
    # Verify and terminate using one handle. A recycled PID cannot redirect it.
    handle = win32api.OpenProcess(win32con.PROCESS_QUERY_INFORMATION | win32con.PROCESS_TERMINATE |
                                  win32con.SYNCHRONIZE, False, pid)
    try:
        if created(handle) != stamp:
            raise ValueError("PID reused")
        proc = psutil.Process(pid)
        argv = proc.cmdline()
        cwd = Path(proc.cwd())
        if ((cwd / argv[-2]).resolve() != Path(__file__).resolve().with_name("launch")
                or (cwd / argv[-1]).resolve() != folder):
            raise ValueError("launch command mismatch")
        win32api.TerminateProcess(handle, 130)
        if win32event.WaitForSingleObject(handle, 5000) != win32event.WAIT_OBJECT_0:
            raise TimeoutError("launch exit unconfirmed")
    finally:
        handle.Close()
    save(log, dump(dict(event="external-stop", pid=pid, created=stamp, end=time.time())) + "\n", "a")


if __name__ == "__main__":
    stop(Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3])
