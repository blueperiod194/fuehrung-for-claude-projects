"""Run from ops with one destination for persistent test evidence. No live seats."""
import json
import os
from pathlib import Path
import re
import runpy
import subprocess as sp
import sys
import time
import unittest
from unittest.mock import patch
from uuid import uuid4

import psutil
import yaml
from fixture import OPS, PY, FAKE, fake_env, front, make, save, roster_section, smoke, fixture_head

sys.path.insert(0, str(OPS / "bin"))
from common import Order, Roster, baseline, changes, header, read, run, sha
from checks import judge, fields
from media import Media, extract
from review import validate
from seats import Seats, WaitCap, delay, error_class, isolation, loaded

fixture_head()
ROOT = Path(sys.argv.pop(1)).resolve() / uuid4().hex[:10]
OUTER_ORDER = Order(Path(os.environ["OPS_TEST_ORDER"])) if os.environ.get("OPS_TEST_ORDER") else None
ROOT.mkdir(parents=True)
print(ROOT, flush=True)


def invoke(d, mode="nothing", expected=0, tool="launch", dry=False, duration=0, **extra):
    command = (FAKE + ["launch"] if tool == "launch" else PY) + [str(OPS/"bin"/tool), str(d)]
    environment = fake_env(mode, duration) | extra
    if dry:
        command.append("--dry-run")
        environment.pop("OPS_EXECUTOR")
    result = sp.run(command, capture_output=True, env=environment, timeout=35)
    if result.returncode != expected:
        raise AssertionError((d, result.returncode, result.stdout, result.stderr))
    return result.stdout.decode("utf-8")


def edit(d, **updates):
    file = d/"order.md"
    _, head, rest = read(file).split("---", 2)
    file.write_text(front(yaml.safe_load(head) | updates) + rest, encoding="utf-8")


def replace_input(d, material):
    path = d/"order.md"
    path.write_text(read(path).replace("## Input\nvalue.txt\n", "## Input\n" + material + "\n"), encoding="utf-8")


class Launch(unittest.TestCase):
    def test_c1_reject_stop_amend_and_baseline(self):
        bad = make(ROOT)
        (bad/"order.md").write_text("---\norder: [\n---", encoding="utf-8")
        invoke(bad, expected=2)
        self.assertIn("rejected", read(bad/"run_log/errors.log"))
        self.assertFalse((bad/"baseline.txt").exists())
        d = make(ROOT)
        invoke(d, expected=4)
        versions = read(d/"run_log/versions.txt")
        for name in ("codex", "claude", "agy"):
            self.assertRegex(versions, rf"(?m)^{name}: (?:codex-cli )?\d+\.\d+\.\d+\b")
        baseline_file = d/"baseline.txt"
        stamp = baseline_file.stat().st_mtime_ns
        for n, props, code in [(1, dict(stop=True), 2), (2, {}, 2), (3, dict(stop=False), 4)]:
            save(d/f"amend-{n:02}.md", front(dict(order=d.name, amend=n, **props)))
            invoke(d, expected=code)
        self.assertEqual(stamp, baseline_file.stat().st_mtime_ns)
        self.assertIn("amend: 3", read(d/"run_log/prompt.txt"))
        d = make(ROOT)
        edit(d, base="0"*40)
        invoke(d, expected=3)
        self.assertIn("reason: baseline", read(d/"hold-01.md"))

    def test_c1_retry_versions(self):
        versions = runpy.run_path(str(OPS/"bin/launch"))["versions"]
        roster = Roster()
        with patch.dict(versions.__globals__, git=lambda *args: "fixture"), patch("subprocess.run") as cli:
            cli.side_effect = [FileNotFoundError("CLI missing"), sp.CompletedProcess([], 0, b"unknown"),
                               sp.CompletedProcess([], 0, b"1.5.32")]
            first = versions(roster)
            self.assertIn("codex error:", first)
            self.assertIn("claude error:", first)
            self.assertIn("agy: 1.5.32", first)
            cli.side_effect = [sp.CompletedProcess([], 0, b"codex-cli 0.177.3"),
                               sp.CompletedProcess([], 0, b"2.1.332 (Claude Code)")]
            second = versions(roster, "codex: CLI missing\n" + first)
            self.assertIn("codex: codex-cli 0.177.3", second)
            self.assertIn("claude: 2.1.332", second)
            self.assertNotIn("agy:", second)
            self.assertEqual(versions(roster, first + second), "")
            self.assertEqual(cli.call_count, 5)

    def test_c1_non_git_snapshot(self):
        d = make(ROOT)
        work = ROOT / "snapshot"
        work.mkdir()
        edit(d, workdir=work.as_posix(), write_scope=[], base="none")
        o = Order(d)
        # A path inside ops still belongs to its parent repo. Simulate a non-Git volume.
        with patch("common.git", return_value=""):
            self.assertTrue(baseline(o))
        save(work/"new.txt", "x")
        self.assertIn((work/"new.txt").as_posix(), json.loads(changes(o))["changed"])

    def test_c1_c3_external_scope(self):
        d = make(ROOT)
        external = ROOT / "external"
        external.mkdir()
        edit(d, write_scope=[external.as_posix()])
        order = Order(d)
        self.assertTrue(baseline(order))
        save(external/"created.txt", "test")
        self.assertIn("created.txt", changes(order, names=True))

    def test_c2_all_argv(self):
        model, effort = re.search(r"model: (\S+) · effort: (\w+)", roster_section("Executor")).groups()
        lookup = Roster().executor_lookup
        self.assertEqual(lookup, ("gpt-6.3-astra", "high"))
        for kind in "code doc lookup pc cad act release".split():
            d = make(ROOT, kind)
            work = d/"work"
            m, e = lookup if kind == "lookup" else (model, effort)
            args = ["codex", "exec", "--json", "-m", m, "-c", f"model_reasoning_effort={e}",
                    "-C", str(work), "-s"]
            if kind in ("code", "doc"):
                args += ["workspace-write", "-c", "sandbox_workspace_write.network_access=true",
                         "--add-dir", str(d), "--add-dir", str(work)]
            elif kind == "lookup":
                args += ["read-only", "-c", "tools.web_search=true", "--output-last-message", str(d/"answer.md")]
            else:
                args += ["danger-full-access"]
            self.assertEqual(json.loads(invoke(d, dry=True)), args + ["-"])
            self.assertFalse((d/"run_log").exists())

    def test_c3_timeout_tree(self):
        d = make(ROOT, budget="2s")
        invoke(d, "tree", 3, duration=120)
        pid = int(read(d/"work/child.pid"))
        self.assertFalse(psutil.pid_exists(pid))
        hold = read(d/"hold-01.md")
        for fragment in ["reason: budget", "safe: unknown", "child.pid"]:
            self.assertIn(fragment, hold)
        print(f"\n{d.name} child PID {pid} gone")

    def test_c4_routes(self):
        for kind, mode, code, output in [
                ("code", "nothing", 4, "run_log/launch.jsonl"), ("doc", "partial", 2, "run_log/errors.log"),
                ("code", "missing-row", 2, "run_log/errors.log"),
                ("pc", "hold", 3, "hold-01.md"), ("lookup", "lookup", 0, "answer.md"),
                ("lookup", "lookup-hold", 3, "hold-01.md"), ("extract", "extract", 0, "extract.md")]:
            d = make(ROOT, kind)
            if kind == "extract":
                replace_input(d, "https://youtu.be/12345678901")
            invoke(d, mode, code)
            self.assertTrue((d/output).is_file())
            if kind == "extract":
                self.assertEqual(header(read(d/output))["source"], "https://youtu.be/12345678901")
            self.assertFalse((d/"critique-01").exists())
            if mode == "nothing":
                self.assertIn('"exit": 7', read(d/output))

    def test_c3_orphan_and_blocked_stdin(self):
        from live_stop import check
        check("budget", ROOT, budget=3)
        start = time.monotonic()
        with self.assertRaises(TimeoutError):
            run(PY + ["-c", "import time; time.sleep(20)"], ROOT, "x" * 1000000, 1, sp.PIPE)
        self.assertLess(time.monotonic()-start, 6)
        with patch("winrun.ThreadPoolExecutor.submit", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                run(PY + ["-c", "import time; time.sleep(20)"], ROOT, "", 10, sp.PIPE)

    def test_c4_act_hash_and_usage(self):
        prior = make(ROOT, "release")
        d = make(ROOT, "act")
        head = Order(d).h["base"]
        for i, target in enumerate(["0"*40, head]):
            edit(d, approvals=["A1"], follows=f"{prior.name} verdict 2026-12-17 head {target} approval A1")
            if i == 0:
                with (d/"order.md").open("a", encoding="utf-8") as f:
                    f.write('A1 | "test" | 2026-12-17 12:00 | thread | test-repo main commit\n')
            (prior/"verdict.md").write_text(
                f'## handin-01 · 2026-12-17 12:00 · test\n- verdict: pass\n- head: "{target}"\n', encoding="utf-8")
            invoke(d, "handin", 3 if not i else 0)
            if not i:
                self.assertIn("hash mismatch", read(d/"hold-01.md"))
                self.assertFalse((d/"run_log/executor.log").exists())
        self.assertTrue((d/"run_log/checks-01/checks.json").exists())
        self.assertEqual(set(json.loads(read(d/"run_log/checks-01/checks.json"))), {"C1", "C2"})
        self.assertFalse((d/"critique-01").exists())
        path = d/"handin-01.md"
        path.write_text(read(path).replace("irreversible: []", "irreversible: [A1]"), encoding="utf-8")
        # Only a fake executor. Approval re-use is its responsibility under amend-02.
        invoke(d, "nothing", 4)
        self.assertIn("earlier hand-in", read(d/"run_log/prompt.txt"))

    def test_c4_act_sha256_list(self):
        for use_list in (True, False):
            source = make(ROOT, smoke=True)
            d = make(ROOT, "act")
            path = source/"work/value.txt"
            if use_list:
                manifest = source/"files.sha256"
                save(manifest, "value.txt " + sha(path) + "\n")
                path = manifest
            else:
                path = source/"work/단일 파일.txt"
                save(path, "source output\n")
            digest = sha(path)
            hand = source/"handin-01.md"
            body = read(hand).split("---", 2)[2].replace(
                "## Result\n", f"## Result\n- `{path.name}`\n- 참고 @ {path.name}\n")
            data = yaml.safe_load(read(hand).split("---", 2)[1])
            hand.write_text(front(data | {"head":digest}) + body, encoding="utf-8")
            edit(d, approvals=["A1"], follows=f"{source.name} verdict 2026-12-17 head {digest} approval A1")
            with (d/"order.md").open("a", encoding="utf-8") as f:
                f.write('A1 | "README about APK checks" | 2026-12-17 12:00 | thread | "수신자" "전달 위치" Output\n')
            save(source/"verdict.md", f'## handin-01 · 2026-12-17 12:00 · test\n- verdict: pass\n- head: "{digest}"\n')
            invoke(d, "nothing", 3)
            self.assertIn("missing or ambiguous output", read(d/"hold-01.md"))
            self.assertFalse((d/"run_log/executor.log").exists())
            body = body.replace("## Result\n", f"## Result\n- Output @ `{path.name}`\n- 참고 @ value.txt\n")
            hand.write_text(front(data | {"head":digest}) + body, encoding="utf-8")
            invoke(d, "nothing", 4)
            self.assertIn("live=" + digest, read(d/"run_log/act.log"))
            save(d/"work"/path.name, read(path))  # a matching copy in the act workdir is irrelevant
            path.write_text("changed", encoding="utf-8")
            invoke(d, "nothing", 3)
            self.assertIn("hash mismatch", read(d/"hold-02.md"))
            hand.write_text(front(data) + body, encoding="utf-8")
            invoke(d, "nothing", 3)
            self.assertIn("hand-in head mismatch", read(d/"hold-03.md"))

    def test_c4_act_ambiguous_output(self):
        source = make(ROOT, smoke=True)
        file = source/"work/value.txt"
        digest = sha(file)
        save(source/"amend-01.md", front(dict(order=source.name, amend=1)) + "## Output\n- 값 @ value.txt\n")
        hand = source/"handin-01.md"
        hand.write_text(read(hand).replace(Order(source).h["base"], digest), encoding="utf-8")
        live = runpy.run_path(str(OPS/"bin/launch"))["output_digest"]
        d = make(ROOT, "act")
        edit(d, approvals=["A1"], follows=f"{source.name} verdict 2026-12-17 head {digest} approval A1")
        save(source/"verdict.md", f'## handin-01 · test\n- verdict: pass\n- head: "{digest}"\n')
        invoke(d, "nothing", 3)
        self.assertIn("missing or ambiguous output", read(d/"hold-01.md"))
        self.assertFalse((d/"run_log/executor.log").exists())
        base = read(hand)
        save(source/"work/other.txt", read(file))
        hand.write_text(base + "## Output\n- 값 @ other.txt\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "order output mismatch"):
            live(source, "handin-01 · test", digest)
        hand.write_text(base + '## Output\n- "값" @ value.txt\n', encoding="utf-8")
        self.assertEqual(live(source, "handin-01 · test", digest), digest)
        hand.write_text(read(hand).replace("## Result\n", "## Result\n- Output @ other.txt\n"), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            live(source, "handin-01 · test", digest)
        hand.write_text(base + '## Output\n- "값" @ value.txt\n', encoding="utf-8")
        save(source/"value.txt", read(file))
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            live(source, "handin-01 · test", digest)

    def test_c4_standalone_amendments(self):
        d = make(ROOT, smoke=True)
        file = d/"handin-01.md"
        original = read(file)
        save(d/"amend-01.md", front(dict(order=d.name, amend=1)) +
             '## Done\n- 추가 C2 | "시험" | 값 | cmd: python -V · cwd: . · pass: 0\n')
        os.utime(file, (time.time()-10,)*2)
        invoke(d, expected=2, tool="critique", dry=True)
        with self.assertRaises(ValueError):
            Order(d).handin(fresh=True)
        file.write_text(original.replace("criteria:\n  C1: pass", "criteria: {}"), encoding="utf-8")
        invoke(d, expected=2, tool="critique")
        file.write_text(original, encoding="utf-8")
        os.utime(file, (time.time()+2,)*2)
        invoke(d, expected=2, tool="critique")
        self.assertFalse((d/"critique-01").exists())

    def test_c4_resume_transcript(self):
        d = make(ROOT, "extract")
        replace_input(d, "https://youtu.be/12345678901")
        o = Order(d)
        o.log.mkdir()
        valid = front(dict(order=d.name, type="extract", media="transcript",
                           source="https://youtu.be/12345678901")) + "## Content\n[00:00] original\n## Gaps\n없음\n"
        invalid = ["extract", front(dict(order="other", type="extract")), front(dict(order=d.name, type="lookup"))]
        invalid += [front(dict(order=d.name, type="extract", media="transcript", source=s))
                    for s in (None, "https://youtu.be/12345678902", "https://other.example/youtu.be/12345678901",
                              "https://youtu.be/123456789010", "local.mp4 | https://youtu.be/12345678901")]
        replies = [(0, json.dumps(dict(result=s)).encode(), None) for s in [*invalid, valid]]
        with patch("media.run", side_effect=[(0,b"original\n",None),(1,b"",None),*replies]) as cli:
            with self.assertRaises(OSError):
                extract(o, None, ["fake","-"], None)
            self.assertEqual(read(d/"transcript.txt"), "original\n")
            o.texts = ["## Input\nhttps://youtu.be/12345678902\n"]
            self.assertEqual(extract(o, None, ["fake","-"], None), 3)
            self.assertEqual(cli.call_count, 2)
            for response in invalid:
                with self.subTest(response=response), self.assertRaises(ValueError):
                    extract(Order(d), None, ["fake","-"], None)
                self.assertFalse((d/"extract.md").exists())
                self.assertEqual(read(d/"transcript.txt"), "original\n")
            self.assertEqual(extract(Order(d), None, ["fake","-"], None), 0)
            self.assertEqual(cli.call_count, 3 + len(invalid))
            self.assertEqual(cli.call_args.args[0][0], "fake")
            self.assertEqual(read(d/"extract.md"), valid)

    def test_c2_read_only_lookup(self):
        d = make(ROOT, "lookup")
        edit(d, write_scope=[])
        with patch("common.SHARED", d/"work"):
            self.assertEqual(Order(d).work, d/"work")
            for kind in ("code", "doc"):
                edit(d, type=kind)
                with self.assertRaisesRegex(ValueError, "outside AX"):
                    Order(d)
            edit(d, type="lookup", write_scope=[str(d/"work")])
            with self.assertRaisesRegex(ValueError, "outside AX"):
                Order(d)

    def test_c5_and_c7_package(self):
        d = make(ROOT)
        (d/"work/value.txt").write_text("4\n\n", encoding="utf-8")
        save(d/"work/untracked.txt", "new")
        invoke(d, "abnormal", FAKE_B="1", ANTHROPIC_TEST="poison", CLAUDE_TEST="poison")
        self.assertIn('"abnormal": true', read(d/"run_log/launch.jsonl"))
        p = d/"critique-01"
        checks = json.loads(read(p/"inputs/checks.json"))
        self.assertEqual(checks["C1"]["result"], "pass")
        self.assertTrue(checks["C2"]["mismatch"])
        self.assertEqual(checks["C2"]["result"], "fail")
        self.assertEqual(checks["C3"]["result"], "unverified")
        for word in ["diff --git", "untracked.txt", "git status -u"]:
            self.assertIn(word, read(p/"inputs/changes.txt"))
        for key, name in json.loads(read(p/"inputs/untracked.json")).items():
            self.assertEqual(name, "untracked.txt")
            self.assertEqual(read(p/"inputs"/key), "new")
        self.assertTrue((p/"inputs/executor-reference-only.log").exists())
        self.assertEqual(len(read(p/"overall.txt").splitlines()), 1)
        self.assertEqual({q.name for q in p.iterdir()}, {"inputs", "inputs.txt", "overall.txt", "_key",
                         "seats", "review.json"})
        report = json.loads(read(p/"review.json"))
        self.assertEqual([f["grade"] for f in report["final"]["findings"]], list("BMN"))
        self.assertEqual(report["head"], Order(d).h["base"])
        self.assertEqual(len(list((p/"seats").iterdir())), 1)
        invoke(d, tool="critique", expected=2)
        invoke(d, expected=4)
        self.assertFalse((d/"critique-02").exists())

    def test_c5_amended_checks(self):
        d = make(ROOT, smoke=True)
        os.utime(d/"handin-01.md", (time.time()-10,)*2)
        save(d/"amend-01.md", front(dict(order=d.name, amend=1)) +
             '## Done\n- 철회 C1\n- 추가 C2 | "시험" | 열기 | file: value.txt\n'
             '- 추가 C3 | "시험" | 값 | cmd: python -B -c "print(42)" · cwd: . · pass: literal:42\n')
        invoke(d, tool="critique", expected=2)
        save(d/"handin-02.md", front(dict(order=d.name, handin=2, complete=True, claimed="candidate",
             head=Order(d).h["base"], criteria={"C2":"unverified", "C3":"unverified"}, irreversible=[])) +
             "## Review\n재검토 완료\n")
        invoke(d, tool="critique")
        inputs = d/"critique-01/inputs"
        result = json.loads(read(inputs/"checks.json"))
        self.assertEqual(set(result), {"C2", "C3"})
        self.assertEqual(result["C2"]["result"], "unverified")
        self.assertEqual(read(inputs/result["C2"]["input"]), "4\n")
        self.assertEqual(result["C3"]["result"], "pass")
        self.assertTrue(result["C3"]["mismatch"])

    def test_c5_direct_exit_codes(self):
        from checks import rerun
        d = make(ROOT, smoke=True)
        order = Order(d)
        order.checks = {f"C{code}{expected}": f'cmd: python -B -c "raise SystemExit({code})" · pass: exit {expected}'
                        for code in (126, 127) for expected in (0, code)}
        result = rerun(order, {"criteria": dict.fromkeys(order.checks, "pass")}, d)
        for code in (126, 127):
            self.assertEqual(result[f"C{code}{code}"]["result"], "pass")
            self.assertEqual(result[f"C{code}0"]["result"], "fail")
            self.assertTrue(result[f"C{code}0"]["mismatch"])
            self.assertEqual(judge(f"exit {code}", code, "", bash=True), "unverified")

    def test_D6_direct_executable_paths(self):
        from checks import check_command, rerun
        for program in ("git", "python", "python3", "node"):
            for path in (program, program + ".exe", "/usr/bin/" + program,
                         rf"C:\tools\{program}.exe", f"C:/Program Files/{program.upper()}.EXE"):
                token = f'"{path}"' if " " in path else path
                with self.subTest(path=path):
                    self.assertEqual(check_command(f'{token} "two words"'), [path, "two words"])
        for cmd, args in [
                ('C:/Python314/python.exe -B -c "import sys; print(sys.version)"',
                 ["C:/Python314/python.exe", "-B", "-c", "import sys; print(sys.version)"]),
                ('"C:/R&D/python.exe" -V', ["C:/R&D/python.exe", "-V"]),
                (r'C:\Python314\python.exe -B tests\test_ops.py _t43',
                 [r'C:\Python314\python.exe', "-B", r'tests\test_ops.py', "_t43"]),
                (r'python -c "print(\"a|b\")" "tests\two words.py"',
                 ["python", "-c", 'print("a|b")', r'tests\two words.py'])]:
            with self.subTest(cmd=cmd):
                self.assertEqual(check_command(cmd), args)
        for cmd in ("C:/bin/notpython.exe", "git.cmd", "python.exe -V | more", "node.exe && git",
                    '"C:/R&D/python.exe" -V | more', 'python -c "print(1)" && git', 'node "$HOME"'):
            self.assertEqual(check_command(cmd), ["bash", "--noprofile", "--norc", "-c", cmd])
        order = Order(make(ROOT, smoke=True))
        exe = Path(sys.executable).as_posix()
        order.checks = {"C1": f'cmd: "{exe}" -B -c "print(42)" · pass: literal:42'}
        result = rerun(order, None, order.log)["C1"]
        self.assertEqual(result["result"], "pass", result)
        self.assertEqual(result["exit"], 0)
        self.assertEqual(read(order.log/"C1.log"), "42\n")

    def test_c5_fields(self):
        self.assertEqual(judge("exit 1", 1, ""), "pass")
        self.assertEqual(judge("literal:done", 0, ""), "fail")
        self.assertEqual(judge("regex:^$", 0, ""), "pass")
        self.assertEqual(judge("regex:^OK$", 0, ""), "fail")
        self.assertEqual(judge("exit 0 (설명)", 0, ""), "pass")
        self.assertEqual(judge("", 0, ""), "unverified")
        d = make(ROOT, smoke=True)
        cmd = 'python -B -c "print(\'test pass: 1 · cwd: a\')"'
        save(d/"amend-01.md", front(dict(order=d.name, amend=1)) +
             f'## Done\n- 추가 C2 | "시험" | 값 | cmd: {cmd} · cwd: . · pass: literal:test pass: 1\n')
        os.utime(d/"handin-01.md", (time.time()-10,)*2)
        self.assertEqual(fields(Order(d).checks["C2"])["cmd"], cmd)
        piped = cmd.replace("·", "|")
        self.assertEqual(fields(f"cmd: {piped} · cwd: . · pass: 0")["cmd"], piped)
        from checks import rerun
        o = Order(d)
        self.assertEqual(rerun(o, o.handin()[1], d)["C2"]["result"], "pass")
        self.assertEqual(judge("출력 없음", 1, ""), "pass")
        self.assertEqual(fields("\x60cmd: python -V\x60 · \x60cwd: .\x60 · \x60pass: 0\x60"),
                         {"cmd":"python -V", "cwd":".", "pass":"0"})
        note = "\x60cmd:\x60 \x60python -B verify.py --ignore a/ --ignore b-\x60 (\x60--ignore\x60 옵션) · cwd: ops · pass: exit 0"
        self.assertEqual(fields(note)["cmd"], "python -B verify.py --ignore a/ --ignore b-")
        self.assertEqual(fields("〃 | 설명 | " + chr(96) + "cmd:" + chr(96) + " git status · cwd: . · pass: 0"),
                         dict(cmd="git status", cwd=".", **{"pass": "0"}))


    def test_done_inline_condition(self):
        for prefix, pattern in [("literal", "LIMITOK"), ("regex", r"test_name \S* \.\.\. ok")]:
            row = f"`cmd:` `python -V` · `cwd:` ops · `pass:` {prefix}: `{pattern}`"
            self.assertEqual(fields(row)["pass"], f"{prefix}: {pattern}")


class Critique(unittest.TestCase):
    def test_final_review_single_opus(self):
        d = make(ROOT)
        invoke(d, "handin", FAKE_B="1")
        first = d/"critique-01"
        seat, = (first/"seats").iterdir()
        self.assertEqual(read(first/"overall.txt").strip(), "critique pass · 1 seats")
        self.assertEqual(read(seat/"inputs/checks.json"), read(first/"inputs/checks.json"))
        self.assertIn("wrong", read(seat/"inputs/C2.log"))
        report = json.loads(read(first/"review.json"))
        self.assertEqual(report["final"]["tools"], "read")
        self.assertTrue(report["final"]["findings"])
        self.assertFalse(any((first/f).exists() for f in ("merged.md", "ratings.json", "deadlocks.json")))
        token = json.loads(read(d/"run_log/final-01.json"))
        self.assertEqual(token, dict(package=first.name, sha256=sha(d/"handin-01.md")))
        invoke(d, tool="critique", expected=2)
        self.assertFalse((d/"critique-02").exists())
        save(d/"amend-01.md", front(dict(order=d.name, amend=1)) +
             "## Rework\n" + read(first/"review.json"))
        invoke(d, "rework")
        second = d/"critique-02"
        fresh, = (second/"seats").iterdir()
        self.assertNotEqual(fresh.name, seat.name)
        self.assertEqual(json.loads(read(second/"review.json"))["handin"], 2)
        self.assertIn(read(first/"review.json"), read(d/"run_log/prompt.txt"))

    def test_review_key(self):
        # No named review: the report is the result, no re-run and no seat.
        d = make(ROOT)
        edit(d, review="none")
        invoke(d, "handin")
        self.assertFalse((d/"critique-01").exists())
        self.assertFalse((d/"run_log/final-01.json").exists())
        self.assertFalse((d/"run_log/checks-01").exists())
        d = make(ROOT)
        edit(d, review="none")
        invoke(d, "unfinished", 4)

        # A loop is complete only with its criteria file.
        d = make(ROOT)
        edit(d, review="loop")
        invoke(d, "handin", 4)
        self.assertFalse((d/"run_log/checks-01").exists())
        d = make(ROOT, smoke=True)
        edit(d, review="loop")
        save(d/"loop.md", "| L1 | rows | python -B count.py | 0 | 3 | 0 |\n")
        os.utime(d/"handin-01.md", (time.time()+2,)*2)
        invoke(d, tool="critique")
        self.assertFalse((d/"run_log/checks-01").exists())
        self.assertFalse((d/"critique-01").exists())

        # A release keeps X, G and O unless it says skip.
        for value, seats in (("none", 3), ("skip", 0)):
            d = make(ROOT, "release", smoke=True)
            edit(d, review=value)
            os.utime(d/"handin-01.md", (time.time()+2,)*2)
            invoke(d, tool="critique")
            found = list((d/"critique-01/seats").iterdir()) if (d/"critique-01").exists() else []
            self.assertEqual(len(found), seats)
            self.assertEqual((d/"run_log/checks-01/checks.json").is_file(), value == "skip")
        for kind, value in (("code", "skip"), ("code", "yes"), ("release", None)):
            d = make(ROOT, kind)
            edit(d, review=value)
            with self.assertRaisesRegex(ValueError, "invalid review"):
                Order(d)
        d = make(ROOT)
        save(d/"amend-01.md", front(dict(order=d.name, amend=1, set={"review": "loop"})))
        self.assertTrue(Order(d).loop)

    def test_self_checked_file_row(self):
        for value, pending in ((None, "critic"), ("skip", "executor")):
            d = make(ROOT, "release", smoke=True)
            path = d/"order.md"
            path.write_text(read(path).replace("## Limits", "| C2 | 〃 | 값이 있다 | file: value.txt |\n## Limits"),
                            encoding="utf-8")
            if value:
                edit(d, review=value)
            from checks import rerun
            target = d/"rerun"
            target.mkdir()
            item = rerun(Order(d), {"criteria": {"C1": "pass", "C2": "pass"}}, target)["C2"]
            self.assertEqual(item["pending"], pending)
            self.assertEqual(item["mismatch"], pending == "critic")
            self.assertEqual("input" in item, pending == "critic")

    def test_completion_required(self):
        for mode in ("unfinished", "no-review"):
            d = make(ROOT)
            invoke(d, mode, 4)
            invoke(d, tool="critique", expected=2)
            self.assertFalse((d/"critique-01").exists())
        for field in ({"complete": "yes"}, {"claimed":"hold"}, {"criteria":{"C1":"fail"}}, {}):
            d = make(ROOT, smoke=True)
            path = d/"handin-01.md"
            data = header(read(path))
            if not field:
                del data["complete"]
            path.write_text(front(data | field) + "## Review\n검토\n", encoding="utf-8")
            invoke(d, tool="critique", expected=2)
            self.assertFalse((d/"critique-01").exists())
        d = make(ROOT, smoke=True)
        os.utime(d/"handin-01.md", (time.time()-5,)*2)
        save(d/"hold-01.md", front(dict(order=d.name, hold=1)))
        invoke(d, tool="critique", expected=2)
        self.assertFalse((d/"critique-01").exists())

    def test_stale_during_done_rerun(self):
        from checks import freeze
        from review import review
        d = make(ROOT, smoke=True)
        o = Order(d)
        submission = o.handin(fresh=True)
        folder = d/"critique-01"
        folder.mkdir()
        inputs, checks = freeze(o, submission, folder)
        with patch.dict(os.environ, fake_env("nothing")):
            seats = Seats(o, Roster(), folder, inputs)
            with submission[0].open("a", encoding="utf-8") as file:
                file.write("changed after freeze\n")
            with self.assertRaisesRegex(ValueError, "hand-in changed"):
                review(seats, checks, submission)
            self.assertFalse(seats.records)
            self.assertFalse((o.log/"final-01.json").exists())

    def test_placeholder_review_rejected(self):
        d = make(ROOT, smoke=True)
        path = d/"handin-01.md"
        body = read(OPS/"policy/templates/handin.md").split("---", 2)[2]
        path.write_text(front(header(read(path))) + body, encoding="utf-8")
        invoke(d, tool="critique", expected=2)
        self.assertFalse((d/"critique-01").exists())

    def test_opus_failure_no_repeat(self):
        d = make(ROOT)
        invoke(d, "handin", expected=5, FAKE_QUOTA="1")
        invoke(d, tool="critique", expected=2)
        self.assertEqual(len(list((d/"critique-01/seats").iterdir())), 1)
        self.assertFalse((d/"critique-01/review.json").exists())
        self.assertFalse((d/"critique-02").exists())

    def test_D7_unknown_category_keeps_blocker(self):
        d = make(ROOT, smoke=True)
        invoke(d, tool="critique", FAKE_B="withdraw", FAKE_B_CATEGORY="verification")
        package = d/"critique-01"
        findings = json.loads(read(package/"review.json"))["final"]["findings"]
        self.assertEqual([(f["grade"], f.get("category")) for f in findings],
                         [("B", "verification"), ("M", "follow-up"), ("N", None)])
        for category in ("follow-up", "decide after live test"):
            with self.subTest(category=category):
                d = make(ROOT, smoke=True)
                invoke(d, tool="critique", expected=2, FAKE_B="withdraw", FAKE_B_CATEGORY=category)
                self.assertIn("invalid finding category", read(d/"run_log/errors.log"))
                self.assertFalse((d/"critique-01/review.json").exists())

    def test_D8_read_only_and_denied_actions(self):
        d = make(ROOT, "release", smoke=True)
        invoke(d, tool="critique")
        package = d/"critique-01"
        self.assertIn("critique pass · 3 seats", read(package/"overall.txt"))
        args = Roster().command("G", d)
        self.assertIn("only the built-in file reader", args[-1])
        self.assertIn("Never use Bash", args[-1])
        self.assertNotIn("--dangerously-skip-permissions", args)
        self.assertEqual(json.loads(args[args.index("--settings")+1]),
                         {"allowNonWorkspaceAccess": False, "disableSlashCommands": True})
        result = json.loads(read(package/"review.json"))
        self.assertEqual(set(result["release"]), {"X", "G"})
        self.assertIn("final", result)
        d = make(ROOT, "release", smoke=True)
        invoke(d, tool="critique", expected=2, FAKE_DENIED="1")
        self.assertIn("denied_actions with empty response", read(d/"run_log/errors.log"))
        failed = d/"critique-01"
        self.assertIn("critique fail · 2 seats", read(failed/"overall.txt"))
        self.assertEqual(len(list((failed/"seats").iterdir())), 2)
        self.assertFalse((failed/"review.json").exists())
        self.assertFalse((d/"run_log/final-01.json").exists())

    def test_c6_refuse_ancestors(self):
        for filename in ("AGENTS.md", "CLAUDE.md"):
            d = make(ROOT)
            save(d/filename, "poison")
            invoke(d, "handin", 2)
            self.assertIn("project instructions", read(d/"run_log/errors.log"))
            with self.assertRaises(ValueError):
                isolation(d)

    def test_c6_roster_cli(self):
        import shlex
        r = Roster()
        d = make(ROOT, "release")
        for key in ("O", "X", "G"):
            line = r.seat(key).split("cli: " + chr(96))[1].split(chr(96))[0]
            expected = shlex.split(line.removesuffix(" < brief.md").replace("<seat>",str(d).replace("\\","/"))
                                   .replace("<inputs>",(d/"inputs").as_posix()))
            actual = [s.replace("\\","/") for s in r.command(key,d)]
            if key == "G":
                self.assertIn("brief.md", actual.pop())
                expected.pop()
            self.assertEqual(actual, expected)
        with patch.object(Path, "expanduser", return_value=d/"absent"):
            self.assertIn("~/.codex/AGENTS.md", loaded(r, "X", False)["files"])
            self.assertIn("~/.gemini/GEMINI.md", loaded(r, "G", False)["files"])
            for key in ("X","G","O"):
                self.assertEqual(loaded(r,key,False)["session_trace"], "measured, not observed")
        invoke(d, "handin")
        self.assertIn("3 seats", read(d/"critique-01/overall.txt"))
        self.assertEqual(len(list((d/"critique-01/seats").iterdir())), 3)
        self.assertTrue((d/"critique-01/release.json").is_file())

    def test_c6_smoke_fixture_only(self):
        d = make(ROOT, smoke=True)
        with patch.dict(os.environ, fake_env("nothing")):
            self.assertEqual(smoke(d), 0)
            self.assertEqual(len(list((d/"critique-01/seats").iterdir())), 1)
        d = make(ROOT, smoke=True)
        def quota(*args):
            return None, "quota"
        with patch.dict(os.environ, fake_env("nothing")), patch.object(Seats, "attempt", side_effect=quota) as calls:
            with patch("sys.stderr"), patch("sys.stdout"):
                self.assertEqual(smoke(d), 2)
            self.assertCountEqual([call.args[1] for call in calls.call_args_list], ["O"])

    def test_c6_private_record_destination(self):
        # Observe the writer in memory. Never open the private directory.
        d = make(ROOT, smoke=True)
        r = Roster()
        (d/"inputs").mkdir()
        save(d/"inputs/checks.json", "{}")
        with patch.dict(os.environ, fake_env("nothing")):
            s = Seats(Order(d), r, d, d/"inputs")
            for key in ("O", "X"):
                s.ask(key, "review", "Zero findings is a valid result. ## Confirmed ## Assumed")
            with patch("seats.save") as output:
                self.assertEqual(s.finish(), 2)
        self.assertEqual([c.args[0].name for c in output.call_args_list], ["run.jsonl"])
        for call in output.call_args_list:
            path, data = call.args
            self.assertEqual(path.parent, d/"_key")
            if path.name == "run.jsonl":
                lines = data.splitlines()
                self.assertEqual(len(lines), 2)
                for line in lines:
                    record = json.loads(line)
                    self.assertEqual(record["result"], "pass")
                    event, = record["sessions"]
                    self.assertTrue(event["model"] and event["session"])
                    self.assertEqual(event["loaded"]["source"], "fake CLI")

    def test_c6_unavailability(self):
        self.assertEqual(delay("Retry-After: 35", 2), 35)
        for msg, expected in [("401 Unauthorized","auth"),("model not found","model-not-found"),
                              ("quota exceeded","quota"),("timeout","timeout")]:
            self.assertEqual(error_class(msg), expected)
        for kind, key, fail, result, n in [("release","G","quota","fail",2),
                ("code","O","auth","fail",1), ("feedback","X","timeout","fail",2)]:
            d = make(ROOT, kind)
            r = Roster()
            r.timing = lambda key: (20, 1, 2)
            s = Seats(Order(d), r, d, d)
            def attempt(key, phase, brief, timeout, events):
                events.append(dict(error=fail))
                return None, fail
            clock = [0]
            def advance(t):
                clock[0] += t
            with patch.object(s, "attempt", attempt), patch("seats.time.monotonic", lambda: clock[0]), \
                    patch("seats.time.sleep", advance):
                with self.assertRaises(WaitCap):
                    s.ask(key, "review", "")
            self.assertEqual(s.records[key]["result"], result)
            self.assertEqual(len(s.records[key]["sessions"]), n)

    def test_verbatim_evidence(self):
        d = make(ROOT)
        evidence = "As the O reviewer, I see a mismatch.\nO 좌석입니다.\nseat: X\nmodel: subject"
        invoke(d, "handin", FAKE_IDENTITY=evidence, FAKE_B="1")
        findings = json.loads(read(d/"critique-01/review.json"))["final"]["findings"]
        self.assertEqual(len(findings), 3)
        for finding in findings:
            self.assertEqual(finding["evidence"], evidence)

    def test_file_inspection_required(self):
        check = {"D1": {"pending":"critic"}}
        report = dict(tools="read", checked="file", files={}, findings=[])
        with self.assertRaisesRegex(ValueError, "missing file"):
            validate(report, check)
        report["files"]["D1"] = dict(result="pass", opened="")
        with self.assertRaisesRegex(ValueError, "missing file"):
            validate(report, check)

    def test_c8_model_ids(self):
        for path in (OPS/"bin").iterdir():
            if path.is_file():
                self.assertNotRegex(read(path), r"gpt-[0-9]|claude-(opus|fable)|gemini-[0-9]")

    def test_c11_reject_foreign_path(self):
        media = Media(ROOT)
        p = ROOT/"unrelated.txt"
        save(p, "unrelated")
        with self.assertRaises(ValueError):
            media.delete(p)
        self.assertTrue(p.exists())
        with media.create(".txt") as (p, f):
            f.write(b"created")
        with patch.object(Path, "unlink") as send:
            with p.open("ab") as f:
                f.write(b"changed")
            with self.assertRaises(ValueError):
                media.delete(p)
            send.assert_not_called()



class Kit63(unittest.TestCase):
    def test_M06_verdict_excluded(self):
        self.assertRegex(read(OPS/"policy/templates/order.md"), r"열지 말 것.*verdict\.md")

    def test_no_mapping_in_executor_reach(self):
        verdict = read(OPS/"policy/templates/verdict.md")
        self.assertNotRegex(verdict.lower(), r"mapping|매핑|_key|label")
        d = make(ROOT)
        save(d/"verdict.md", verdict + "\nverdict-only-sentinel\n")
        invoke(d, "handin", FAKE_B="1")
        self.assertEqual(read(d/"verdict.md"), verdict + "\nverdict-only-sentinel\n")
        self.assertNotIn("verdict-only-sentinel", read(d/"run_log/prompt.txt"))
        package = d/"critique-01"
        self.assertFalse((package/"inputs/verdict.md").exists())
        self.assertEqual(set(json.loads(read(package/"review.json"))), {"order","handin","head","final"})
        for path in [*package.glob("*"), *(package/"inputs").glob("*"), *(d/"run_log").glob("*")]:
            if path.is_file():
                self.assertNotRegex(read(path), r'(?im)^- mapping:|"(?:mapping|labels|own)"\s*:|verdict-only-sentinel')
        self.assertFalse(list(package.glob("*mapping*")))

    def test_templates_match_kit(self):
        policy = OPS/"policy"
        kit = read(policy/"order_kit_v6_6.md")
        names = re.findall(r"^## (templates/[\w-]+\.md|AGENTS\.md)\b", kit, re.M)
        self.assertCountEqual(names, ["AGENTS.md"] +
                              ["templates/"+p.name for p in (policy/"templates").glob("*.md")])
        for name in names:
            with self.subTest(name=name):
                block = kit.split("## "+name, 1)[1].split("\n", 1)[1]
                if block.startswith("```markdown\n"):
                    block = block.split("\n", 1)[1].split("\n```", 1)[0]
                else:
                    block = block.split("\n## ", 1)[0].strip()
                self.assertEqual((policy/name).read_bytes(), (block+"\n").encode())
        self.assertIn("자체 생성 파일 영구 삭제", read(policy/"templates/handin.md"))
        self.assertIn("verdict.md", read(policy/"templates/order.md"))

    def test_M07_no_merge_without_findings(self):
        d = make(ROOT, smoke=True)
        invoke(d, tool="critique")
        package = d/"critique-01"
        seat, = (package/"seats").iterdir()
        self.assertIn("checks.json", read(seat/"brief.md"))
        self.assertEqual(json.loads(read(package/"review.json"))["final"]["findings"], [])
        self.assertFalse((package/"merged.md").exists())

    def test_D2_D3_brief(self):
        for name in ("general", "none", "no-such-principles", "../general", None):
            d = make(ROOT, smoke=True)
            if name is None:
                path = d/"order.md"
                path.write_text(read(path).replace("principles: general\n", ""), encoding="utf-8")
            else:
                edit(d, principles=name)
            os.utime(d/"handin-01.md", (time.time()+2,)*2)
            ok = name in ("general", "none")
            invoke(d, tool="critique", expected=0 if ok else 2)
            seats = d/"critique-01/seats"
            if not ok:
                self.assertIn("principles", read(d/"run_log/errors.log"))
                if name is None:
                    self.assertIn("invalid principles name", read(d/"run_log/errors.log"))
                self.assertFalse(seats.exists() and list(seats.iterdir()))
                continue
            # fake.py compares the received bytes with the policy independently.
            briefs = [read(s/"brief.md") for s in seats.iterdir()]
            self.assertEqual(sum('goes to "follow-up", not B.' in b for b in briefs), 1)
            self.assertEqual(sum("## 8. Project critique principles" in b for b in briefs),
                             1 if name == "general" else 0)

    def test_D4_feedback(self):
        d = make(ROOT, "feedback")
        edit(d, target="none", write_scope=[])
        source = d/"work/기획 초안.md"
        save(source, "요청과 원문\n")
        replace_input(d, "- value.txt " + "0"*64)
        amendment = front(dict(order=d.name, amend=1)) + (
            f'## Input\n- "{source.name}" · sha256: "{sha(source)}"\n'
            f'- value.txt {sha(d/"work/value.txt")}\n## Done\n- 철회 C2\n- 철회 C3\n'
            '- 추가 D1 | "확인" | 원문 | file: 기획 초안.md\n')
        save(d/"amend-01.md", amendment)
        invoke(d, "handin", FAKE_B="1")
        package = d/"critique-01"
        self.assertIn("critique pass", read(package/"overall.txt"))
        feedback = json.loads(read(package/"feedback.json"))
        self.assertEqual(feedback["findings"][1]["category"], "follow-up")
        self.assertEqual(len(list((package/"seats").iterdir())), 1)
        self.assertFalse((package/"review.json").exists())
        inputs = package/"inputs"
        self.assertEqual(read(inputs/"material-001-기획 초안.md"), read(source))
        self.assertEqual(read(inputs/"amend-01.md"), amendment)
        checks = json.loads(read(inputs/"checks.json"))
        self.assertEqual(set(checks), {"C1", "D1"})
        self.assertEqual(checks["C1"]["result"], "pass")
        self.assertFalse(checks["C1"]["mismatch"])
        self.assertIsNone(checks["C1"]["claimed"])
        for file in ("changes.txt", "baseline.txt", "executor-reference-only.log", "C2.log", "handin-01.md"):
            self.assertFalse((inputs/file).exists())
        for file in ("run_log/executor.log", "run_log/prompt.txt", "handin-01.md", "verdict.md"):
            self.assertFalse((d/file).exists())
        source.write_text("changed", encoding="utf-8")
        invoke(d, "handin", expected=2)
        self.assertIn("hash mismatch", read(d/"run_log/errors.log"))
        self.assertFalse((d/"critique-02/seats").exists())
        self.assertFalse((d/"critique-02/inputs/C1.log").exists())
        self.assertFalse((d/"run_log/prompt.txt").exists())

    def test_D4_feedback_without_checks(self):
        d = make(ROOT, "feedback")
        edit(d, target="none", write_scope=[], principles="none")
        replace_input(d, "value.txt " + sha(d/"work/value.txt"))
        save(d/"amend-01.md", front(dict(order=d.name, amend=1)) +
             "## Done\n- 철회 C1\n- 철회 C2\n- 철회 C3\n")
        invoke(d, tool="critique")
        self.assertEqual(json.loads(read(d/"critique-01/inputs/checks.json")), {})
        self.assertFalse((d/"baseline.txt").exists())

    def media_launch(self, kind, denied=False, wrong_source=False):
        d = make(ROOT, "extract")
        edit(d, media=kind, target="none", write_scope=[])
        source = d/"work/원본 파일.mp4"
        save(source, "untouched")
        url = "https://youtu.be/12345678901"
        replace_input(d, url if kind == "video" else
                      f'- source: "{source.name}"' + ("\n- interval: 2s" if kind == "frames" else ""))
        o = Order(d)
        o.log.mkdir()
        launch = runpy.run_path(str(OPS/"bin/launch"))["launch"]
        def fake(argv, cwd, prompt, timeout, out, err):
            print(kind, argv, file=trace, flush=True)
            response = run([*FAKE, "media", *argv], cwd, prompt, timeout, out, err)
            if wrong_source and argv[0] in ("codex", "agy"):
                rc, raw, errors = response
                token = b"12345678901" if kind == "video" else b".mp4"
                self.assertIn(token, raw)
                return rc, raw.replace(token, b"12345678902" if kind == "video" else b".wav"), errors
            return response
        outer = OUTER_ORDER or next((Order(p) for p in ROOT.parents if (p/"order.md").is_file()), None)
        deleted = []
        original = Path.unlink
        def unlink(path):
            self.assertEqual(path.parent, d)
            self.assertNotEqual(path, source)
            self.assertNotIn(path, deleted)
            if outer:
                outer.recheck()
            deleted.append(path)
            if denied:
                raise PermissionError("simulated denial")
            original(path)
            print("deleted", path, file=trace, flush=True)
        with (o.log/"media.log").open("x", encoding="utf-8") as trace, \
                patch.dict(launch.__globals__, begin=lambda *a: True, versions=lambda *a: ""), \
                patch.dict(os.environ, OPS_EXECUTOR=""), patch("media.run", fake), patch.object(Path, "unlink", unlink):
            if wrong_source:
                with self.assertRaisesRegex(ValueError, "extract source mismatch"):
                    launch(o, Roster(), False)
            else:
                status = launch(o, Roster(), False)
        self.assertEqual(read(source), "untouched")
        if denied:
            self.assertEqual(status, 3)
            self.assertEqual(len(deleted), 1)
            self.assertTrue(deleted[0].exists())
            self.assertIn("reason: access", read(d/"hold-01.md"))
            self.assertIn("simulated denial", read(d/"hold-01.md"))
            self.assertFalse((d/"extract.md").exists())
        else:
            expected = {source.parent, d/"order.md", d/"baseline.txt", o.log}
            if not wrong_source:
                self.assertEqual(status, 0, read(o.log/"executor.log"))
                text = read(d/"extract.md")
                self.assertIn("[00:00] 원문", text)
                returned = header(text)["source"]
                if kind == "video":
                    self.assertEqual(returned, "https://www.youtube.com/watch?v=" + url.rsplit("/", 1)[1])
                else:
                    self.assertEqual(Path(returned), source)
                expected.add(d/"extract.md")
            self.assertEqual(len(deleted), 4 if kind == "frames" else 1)
            self.assertEqual(set(d.iterdir()), expected)
            self.assertEqual(read(o.log/"delete.log").splitlines(), list(map(str, deleted)))
            self.assertTrue(all(not path.exists() for path in deleted))

    def test_D5_av_and_download(self):
        for kind in ("frames", "audio", "video"):
            self.media_launch(kind)
            self.media_launch(kind, wrong_source=True)

    def test_D6_one_failure_no_retry(self):
        m = Media(ROOT)
        with patch.object(Path, "unlink") as attempt:
            for path in (ROOT/"*.txt", ROOT/"?", ROOT, ROOT/"foreign", ROOT/"[a].txt"):
                with self.assertRaises(ValueError):
                    m.delete(path)
            attempt.assert_not_called()
        self.media_launch("frames", denied=True)

    def test_K01_output_before_digest(self):
        d = make(ROOT, smoke=True)
        hand = d/"handin-01.md"
        file = d/"work/value.txt"
        digest = sha(file)
        save(d/"work/other.txt", read(file))
        base = read(hand).replace(Order(d).h["base"], digest)
        hand.write_text(base + '\n## Output\n- "test result" @ value.txt\n', encoding="utf-8")
        live = runpy.run_path(str(OPS/"bin/launch"))["output_digest"]
        hand.write_text(read(hand).replace("## Result\n", "## Result\n참고 \x60unrelated.sha256\x60\n"), encoding="utf-8")
        self.assertEqual(live(d, "handin-01 · test", digest), digest)
        hand.write_text(read(hand).replace("## Changes\n", "## Changes\n- \x60other.txt\x60\n"), encoding="utf-8")
        file.write_text("changed", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            live(d, "handin-01 · test", digest)
        hand.write_text(read(hand) + "- second @ other.txt\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            live(d, "handin-01 · test", digest)
        manifest = d/"files.sha256"
        save(manifest, f"value.txt {digest}\n")
        hand.write_text(base.replace(digest, sha(manifest)) + "## Output\n- 목록 @ files.sha256\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "item hash mismatch"):
            live(d, "handin-01 · test", sha(manifest))

    def test_m01_output_paths(self):
        for name in ("기획 초안.md", "README"):
            source = make(ROOT, smoke=True)
            value = source/"work/value.txt"
            digest = sha(value)
            save(source/"work"/name, read(value))
            order = source/"order.md"
            order.write_text(read(order).replace("<!-- 인계본과 재실행 결과 -->", name), encoding="utf-8")
            hand = source/"handin-01.md"
            base = read(hand).replace(Order(source).h["base"], digest) + "## Output\n"
            save(source/"verdict.md", f'## handin-01 · test\n- verdict: pass\n- head: "{digest}"\n')
            with self.subTest(name=name, case="match"):
                hand.write_text(base + name + "\n", encoding="utf-8")
                live = runpy.run_path(str(OPS/"bin/launch"))["output_digest"]
                self.assertEqual(live(source, "handin-01 · test", digest), digest)
            for body, reason in [("- value.txt\n", "order output mismatch"),
                                 (f"- value.txt\n- {name}\n", "missing or ambiguous output"),
                                 (f"- {name}\n## Output \t\n- value.txt\n", "missing or ambiguous output")]:
                with self.subTest(name=name, body=body):
                    hand.write_text(base + body, encoding="utf-8")
                    d = make(ROOT, "act")
                    edit(d, approvals=["A1"], follows=f"{source.name} verdict 2026-12-17 head {digest} approval A1")
                    invoke(d, "nothing", 3)
                    self.assertIn(reason, read(d/"hold-01.md"))
                    self.assertFalse((d/"run_log/executor.log").exists())

    def test_K03_scope_amendment(self):
        for use_git in (False, True):
            d = make(ROOT)
            old, added = d/"old.txt", d/"extra.txt"
            for path in (old, added):
                save(path, "existing")
            edit(d, write_scope=[old.as_posix()], base="none")
            if use_git:
                self.assertTrue(baseline(Order(d)))
            else:
                with patch("common.git", return_value=""):
                    self.assertTrue(baseline(Order(d)))
            original = read(d/"baseline.txt")
            save(d/"amend-01.md", front(dict(order=d.name, amend=1, set={"write_scope":[added.as_posix()]})))
            def compare():
                return json.loads(changes(Order(d)).split("\nexternal write_scope\n")[-1])
            self.assertEqual(compare()["changed"], [])
            self.assertEqual(compare()["unverified"], [added.as_posix()])
            old.write_text("changed size", encoding="utf-8")
            self.assertEqual(compare()["changed"], [old.as_posix()])
            self.assertEqual(read(d/"baseline.txt"), original)

    def test_K04_empty_literal(self):
        for condition in ('literal:""', 'literal: ""', 'literal:"  "', "literal:''", '""'):
            self.assertEqual(judge(condition, 1, ""), "unverified")
        self.assertEqual(judge('literal:"found"', 0, "found"), "pass")

    def test_K05_inline_pass(self):
        row = '"원문" | 값 | \x60cmd:\x60 \x60python -V\x60 · cwd: . · \x60pass:\x60 \x60exit 0\x60 (check output)'
        self.assertEqual(judge(fields(row)["pass"], 0, ""), "pass")
        self.assertEqual(judge(fields(row)["pass"], 1, ""), "fail")

    def test_K06_retry_lookup(self):
        d = make(ROOT, "lookup")
        invoke(d, "malformed", 2)
        self.assertFalse((d/"answer.md").exists())
        logged, = (d/"run_log").glob("invalid-answer-*.md")
        self.assertEqual(read(logged), "missing header")
        invoke(d, "lookup")
        valid = read(d/"answer.md")
        invoke(d, "malformed", 2)
        self.assertEqual(valid, read(d/"answer.md"))
        self.assertEqual(read(d/"run_log/executor.log").count("malformed"), 1)

    def test_M04_launch_replaced_input(self):
        old, new = "https://youtu.be/12345678901", "https://youtu.be/12345678902"
        for stale in (False, True):
            with self.subTest(stale=stale):
                d = make(ROOT, "extract")
                replace_input(d, old)
                save(d/"amend-01.md", front(dict(order=d.name, amend=1)) + f"## Input\n{new}\n")
                save(d/"amend-02.md", front(dict(order=d.name, amend=2, set={"budget": "40s"})))
                if stale:
                    invoke(d, "extract", 2, FAKE_SOURCE=old)
                    self.assertIn("extract source mismatch", read(d/"run_log/errors.log"))
                else:
                    invoke(d, "extract")
                    self.assertEqual(header(read(d/"extract.md"))["source"], new)

    def test_M04_fake_local_source(self):
        for kind in ("frames", "audio"):
            d = make(ROOT, "extract")
            edit(d, media=kind)
            for name in ("original.mp4", "other.mp4"):
                save(d/"work"/name, "fixture")
            replace_input(d, "source: original.mp4\ninterval: 2")
            invoke(d, "extract", expected=2, FAKE_SOURCE="other.mp4")
            self.assertIn("extract source mismatch", read(d/"run_log/errors.log"))

    def test_M05_youtube_host_boundary(self):
        embedded = "https://other.example/youtu.be/12345678901"
        d = make(ROOT, "extract")
        replace_input(d, embedded)
        o = Order(d)
        o.log.mkdir()
        with patch("media.run") as calls:
            self.assertEqual(extract(o, None, ["fake","-"], None), 3)
            calls.assert_not_called()
        self.assertIn("reason: ambiguity", read(d/"hold-01.md"))
        url = "https://youtu.be/12345678902"
        mixed = f"## Input\n{embedded}\n- [영상]({url})\n"
        save(d/"amend-01.md", front(dict(order=d.name, amend=1)) + mixed)
        text = front(dict(order=d.name, type="extract", media="transcript", source=url))
        with patch("media.run", side_effect=[(0,b"caption",None),(0,json.dumps(dict(result=text)).encode(),None)]) as calls:
            self.assertEqual(extract(Order(d), None, ["fake","-"], None), 0)
            self.assertEqual(calls.call_args_list[0].args[0][-1], "12345678902")
        fake = make(ROOT, "extract")
        replace_input(fake, embedded)
        save(fake/"amend-01.md", front(dict(order=fake.name, amend=1)) + mixed)
        invoke(fake, "extract")
        self.assertEqual(header(read(fake/"extract.md"))["source"], url)

    def test_M05_youtube_boundaries_and_context(self):
        from media import extract_source
        d = make(ROOT, "extract")
        order = Order(d)
        url = "https://youtu.be/12345678902"
        nested = "https://other.example/a(youtu.be/12345678901)"
        for bad in (nested, "//other.example/path/(youtu.be/12345678901)",
                    "ftp://host.example/q=(youtu.be/12345678901)",
                    "https://host.example/x=“youtu.be/12345678901”"):
            order.texts = [f"## Input\n{bad}\n"]
            self.assertIsNone(extract_source(order))
        for token in (f"영상:{url}", f"“{url}”", f"（{url}）", f"[영상]({url})",
                      "https://www.youtube.com/watch?v=12345678902&t=1", "youtu.be/12345678902"):
            with self.subTest(token=token):
                order.texts = [f"## Input\n{nested}\n## Context\n- {token}\n"]
                self.assertEqual(extract_source(order), "12345678902")
        order.texts = [f"## Input\n{url}\nhttps://youtu.be/12345678901\n"]
        self.assertIsNone(extract_source(order))

    def test_K07_replaced_input(self):
        d = make(ROOT, "extract")
        replace_input(d, "https://youtu.be/12345678901")
        save(d/"amend-01.md", front(dict(order=d.name, amend=1)) + "## Input\nhttps://youtu.be/12345678902\n")
        o = Order(d)
        o.log.mkdir()
        text = front(dict(order=d.name, type="extract", media="transcript", source="https://youtu.be/12345678902"))
        with patch("media.run", side_effect=[(0,b"caption",None),(0,json.dumps(dict(result=text)).encode(),None)]) as calls:
            self.assertEqual(extract(o, None, ["fake","-"], None), 0)
            self.assertEqual(calls.call_args_list[0].args[0][-1], "12345678902")
            self.assertIn("12345678902 " + sha(d/"transcript.txt"), read(o.log/"transcript.log"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
