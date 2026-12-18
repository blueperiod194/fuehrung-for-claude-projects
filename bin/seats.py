"""Fresh CLI invocations. Private telemetry is write-only during a review."""
from datetime import datetime
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import time
from uuid import uuid4

from common import dump, git, read, run, save


class WaitCap(Exception):
    pass


def isolation(seat):
    for p in (seat, *seat.parents):
        for name in ("AGENTS.md", "CLAUDE.md"):
            if os.path.lexists(p / name):
                raise ValueError(f"project instructions in {p}")


def error_class(message):
    for kind, pattern in [
        ("auth", r"unauthorized|authentication|not logged in|please log in|invalid api key|\b401\b"),
        ("model-not-found", r"model.{0,100}(not.found|does not exist|not supported)|model_not_found"),
        ("quota", r"quota|rate.limit|usage.limit|out of credits|\b429\b"),
        ("timeout", r"timed? ?out|timeout")]:
        if re.search(pattern, message, re.I):
            return kind
    return "error"


def delay(message, fallback):
    m = re.search(r"retry[ -]after[:= ]+(\d+)", message, re.I)
    if m:
        return max(1, int(m[1]))
    m = re.search(r"reset\w*[ _-]*(?:at)?[\"' :=]+(\d{10}\b|\d{4}-\d\d-\d\d[T ][\d:.+Z-]+)", message, re.I)
    if m:
        stamp = int(m[1]) if m[1].isdigit() else datetime.fromisoformat(m[1]).timestamp()
        return max(1, stamp - time.time())
    m = re.search(r"resets? (?:at )?(\d{1,2})(?::(\d\d))?\s*(am|pm)?", message, re.I)
    if m:
        hour, minute, ampm = m.groups()
        h = int(hour) if not ampm else int(hour) % 12 + 12 * (ampm.lower() == "pm")
        now = datetime.now()
        return (now.replace(hour=h, minute=int(minute or 0), second=0) - now).total_seconds() % 86400
    return fallback


def parse_json(text):
    match = re.fullmatch(r"\s*\x60{3}(?:json)?\s*(.*?)\s*\x60{3}\s*", text, re.S)
    return json.loads(match[1] if match else text)


def loaded(roster, key, fake):
    if fake:
        return {"source": "fake CLI", "files": []}
    section = roster.seat(key)
    context = re.search(r"^- still loads: (.*)$", section, re.M)[1]
    files = {}
    for name in re.findall(r"~/[\w./-]+", context):
        p = Path(name).expanduser()
        files[name] = p.stat().st_size if p.is_file() else None
    return {"source": "roster measurement + local file sizes", "context": context,
            "files": files, "session_trace": "measured, not observed"}


class Seats:
    def __init__(self, order, roster, folder, inputs):
        self.o, self.roster, self.folder, self.inputs = order, roster, folder, inputs
        self.key = folder / "_key"
        self.key.mkdir()
        self.seats = folder / "seats"
        self.seats.mkdir()
        isolation(self.seats)
        self.fake = os.environ.get("OPS_SEAT_CLI")
        self.records = {}

    def attempt(self, key, phase, brief, timeout, events):
        self.o.recheck()
        session = uuid4().hex
        seat = self.seats / session
        seat.mkdir()
        isolation(seat)
        git(seat, "init", "-q")
        shutil.copytree(self.inputs, seat / "inputs")
        save(seat / "brief.md", brief)
        args = self.roster.command(key, seat)
        model = args[args.index("-m" if "-m" in args else "--model")+1]
        event = dict(phase=phase, session=session, model=model, argv=args,
                     loaded=loaded(self.roster, key, self.fake))
        events.append(event)
        command = json.loads(self.fake) + args if self.fake else args
        isolation(seat)
        try:
            rc, stdout, stderr = run(command, seat, "" if key == "G" else brief, timeout, sp.PIPE, sp.PIPE)
        except TimeoutError:
            event["error"] = "timeout"
            return None, "timeout"
        except OSError as exc:
            event["error"] = "error"
            event["failure"] = str(exc)
            return None, str(exc)
        event["exit"] = rc
        event["bytes"] = {"stdout": len(stdout), "stderr": len(stderr)}
        for name, raw in (("stdout", stdout), ("stderr", stderr)):
            (self.key / f"{session}.{name}").write_bytes(raw)
        out, err = (raw.decode("utf-8-sig", "replace") for raw in (stdout, stderr))
        message = out + "\n" + err
        try:
            if args[0] == "codex":
                output = seat / "out.md"
                event["bytes"]["out.md"] = output.stat().st_size if output.is_file() else None
                m = re.search(r"session id:\s*(\S+)", err)
                if m:
                    event["cli_session"] = m[1]
                if not rc:
                    out = read(output)
            else:
                obj = json.loads(out)
                event["cli_session"] = obj.get("session_id") or obj.get("sessionId")
                if obj.get("is_error") or obj.get("error"):
                    rc = 1
                out = obj.get("result") or obj.get("response") or obj.get("text")
                if key == "G" and obj.get("denied_actions") and (not out or not str(out).strip()):
                    # Diagnostics can contain "--print-timeout" even on a permission denial.
                    event["failure"] = "denied_actions with empty response"
                    event["error"] = "denied_actions"
                    return None, event["failure"]
            if not rc and out:
                value = parse_json(out) if isinstance(out, str) else out
                if isinstance(value, dict):
                    if args[0] != "codex":
                        save(seat / "out.md", out if isinstance(out, str) else dump(value))
                    event["result"] = "pass"
                    return value, ""
        except (ValueError, OSError, AttributeError) as exc:
            event["failure"] = str(exc)
        event.setdefault("failure", "CLI exit or error response" if rc else "missing JSON object")
        event["error"] = error_class(message)
        return None, message

    def ask(self, key, phase, brief):
        timeout, retry, cap = self.roster.timing(key)
        record = self.records.setdefault(key, {"seat": key, "sessions": []})
        events = record["sessions"]
        deadline = time.monotonic() + cap
        record["result"] = "fail"
        while time.monotonic() < deadline:
            result, message = self.attempt(key, phase, brief, min(timeout, deadline-time.monotonic()), events)
            if result is not None:
                record["result"] = "pass"
                return result
            category = events[-1]["error"]
            save(self.key / "errors.jsonl", dump(events[-1]) + "\n", "a")
            if category == "denied_actions":
                raise ValueError(events[-1]["failure"])
            if category == "error":
                raise ValueError("CLI failed or invalid JSON")
            if key == "O":
                raise WaitCap  # Never create a second Opus session on this hand-in.
            pause = delay(message, retry) if category == "quota" else retry
            time.sleep(max(0, min(pause, deadline-time.monotonic())))
        raise WaitCap

    def finish(self):
        lines = [dump(self.records[k]) + "\n" for k in sorted(self.records)]
        save(self.key / "run.jsonl", "".join(lines))
        return len(lines)
