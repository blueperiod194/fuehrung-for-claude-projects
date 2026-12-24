# Order kit v6.6 (PC `C:/Example/ops/`, a local git repo: `policy/` (AGENTS.md, templates, roster), `bin/` (launch, critique), `orders/`, `panels/`; no AGENTS.md or CLAUDE.md at the repo root)

Header keys and enumerated values (types, codes, IDs): ASCII English; paths, titles and quotes may be UTF-8 inside double quotes. Section headings: fixed English. Content: Korean; done rows and approvals quote the user verbatim. YAML: block style, hashes and commit IDs in double quotes, forward-slash paths; parsed with PyYAML `safe_load`; a header that does not parse is rejected and reported.

**Hard limit** (§3). Start fresh, one PC session per order. Read state from its order folder, never conversation history. Relay only. Close when the order ends, including any post-verdict commit. The app Orchestrator alone writes orders and amendments, judges, summarizes and issues verdicts. The PC session only copies unchanged, starts and stops as directed, relays results and makes the instructed commit.

## Order folder
```
ops/orders/B-YYMMDD-NN/
  order.md          written once by the Orchestrator; never edited
  amend-01.md ...   numbered
  baseline.txt      taken by the launch line at the first start only (git commit, or path + size + mtime of workdir and write scope)
  hold-01.md ...    written by Executor (or by the launch line on the time limit)
  answer.md         lookup only
  extract.md, transcript.txt   extract only
  (feedback: no hand-in or verdict; critique-01/ holds the feedback package)
  handin-01.md ...  a new number for each hand-in
  loop.md           review: loop only; criteria and the values of each round, written by Executor
  critique-01/ ...  release and feedback only: inputs/, inputs/checks.json, review.json (feedback uses feedback.json), seats/, private _key/ run record
  verdict.md        one entry per package, no identity key. accepted: / cancelled: closes the order
  run_log/          checks-NN/ (`release` with `review: skip` and `act`: checks.json and row logs), launch flags, versions, policy commit, exit code; executor.log
```

## templates/order.md
```markdown
---
order: B-YYMMDD-NN
type: code            # code | doc | pc | cad | lookup | extract | feedback | release | act
target: isolated      # prod | device | isolated | candidate | none (lookup, extract, feedback)
workdir: "C:/..."
write_scope:          # paths the run may write besides the order folder; under C:/Example/Shared only inside .../AX
  - "C:/..."
base: none            # "commit or snapshot" if known; else the launch line records it in baseline.txt
budget: 3h            # wall-clock limit for one start
media: none           # extract only: transcript | video (YouTube) | frames | audio (other files)
review: none          # none | loop (사용자가 '루프식 피드백'을 말했을 때만). v6.4 이하 지침을 쓰는 프로젝트는 이 줄을 지운다. release의 검토 생략 두 경우만 skip
principles: general   # file name under ops/policy/principles/ (routing rules §8); none if the project has none
approvals: []         # IDs of rows in Approvals; [] = no irreversible or outward act allowed
follows: none         # linked order, or for act: "<order> verdict <date> head <hash> approval <ID>"
---
## Context
- 사용자와 목적: <사용자 원문 인용>
- 환경: <기기·폴더·계정·도구 버전>
- 현재 상태: <된 것, 실패한 시도, 알려진 함정>
- 제약: <시간, 돈, 회사 자료, 건드리면 안 되는 것>
- 클라우드에만 있는 자료: <관련 부분 원문 그대로 + 출처>
- 경로:
  - 읽기 범위 (넓게): <경로>
  - 시작점 (3–5개): <경로> — <한 줄>
  - 믿지 말 것·열지 말 것: <오래된 사본, 회사 원본, _key/, _own/, seats/, verdict.md>
  - 쓰기 범위 (좁게): <작업 폴더만>

## Intent
- 목적: <왜, 사용자 원문 근거>
- 끝 상태: <끝났을 때 사용자 쪽에서 달라져 있는 것>
- 완료 기준에 없는 경우의 판단 기준: <예: "데이터를 잃을 수 있으면 보류">
- 충돌 시: <A> > <B>

## Input
- <읽을 경로·자료>
- 확정(재론 금지): <결정>

## Output
- <인계 때 있어야 할 것 @ 위치>

## Done
| ID | 사용자 말 (원문) | 끝 상태 | 확인 방법 |
|---|---|---|---|
| C1 | "…" | … (해석이면 표시) | `cmd:` 명령 · `cwd:` 폴더 · `pass:` 통과 조건 — 또는 `file:` 열어 볼 것 (명령으로 확인할 수 없을 때만, 검토 좌석이 없으면 Executor 자체 확인으로 남는다) — 또는 `user-observed:` 누가 어디서 무엇을 보면 통과 |

## Limits
- 범위 밖: …
- 금지: … (AGENTS.md를 더 좁힐 수만 있음)
- 프로젝트 레드라인: <routing rules §8 슬롯에서 레드라인인 항목 원문, 없으면 없음>

## Approvals
없음
<!-- A1 | "원문" | YYYY-MM-DD HH:MM | 출처 | 범위 -->
```
Approval scope by action:
- files (delete, move, copy outside workdir): a numbered list of paths with each file's size and mtime (or the list file Executor produced, by path and sha256), count, destination. Before acting, Executor checks each listed file still has that size and mtime and each listed folder holds the same files; anything new, changed or missing is not acted on and goes into a hold.
- git push: repo, branch, and the commit, or "the commit the pass verdict names".
- install or deploy: target machine or service, version or installer hash.
- send or upload: recipient or destination, and content path + sha256, or "the Output <name> at the hash the pass verdict names".
- `repeat: true` on every approval except money, company originals and sends to other people (standing by default, instructions §3).

## templates/handin.md (`handin-NN.md`)
```markdown
---
order: B-YYMMDD-NN
handin: 1
complete: false       # 실행과 자체 점검을 마쳤다고 스스로 판정한 새 인계에서만 true
claimed: isolated     # equals target only if every row passes where its check says
head: "<commit | sha256 of the one Output file | sha256 of a list file of `path sha256` lines | none>"
criteria:
  C1: pass            # pass | fail | unverified, every ID in force
irreversible: []      # 모든 불가역·대외 행위를 Changes에도 기록. 승인 사용 시 해당 ID, 자체 생성 파일 영구 삭제 시 삭제 사실과 경로 목록 참조를 적는다. 행위가 없을 때만 [].
---
## Result
<결과 위치와 받는 사람이 알아야 할 내용 전부. 줄 수 제한 없음>
## Reading
<명령을 어떻게 읽었는지, 가정>
## Criteria
| ID | 판정 | 관측값 | 근거 경로 | 근거 출처 @환경·버전 | 관측 시각 |
## Review
- <점검한 내용, 발견과 처리·재검사 근거, 남은 것. `review: loop`이면 loop.md의 기준별 회차 값>
## Changes
- 저장소: <base..head>
- 삭제·이동·전송·설치 등 모든 행위(저장소 안팎): <대상과 경로 목록 | 사용한 승인 ID 또는 자체 생성 근거 | 결과> 또는 없음
## Deviations
- <명령과 다르게 한 것 | 이유 | 기준 ID> 또는 없음
## Responses (rework only)
| 지적 | fixed (재실행 근거) / refuted (근거) / deferral proposed |
## Open
- 미확인·알려진 결함, 다음 세션 첫 행동
```

## templates/hold.md (`hold-NN.md`)
```markdown
---
order: B-YYMMDD-NN
hold: 1
reason: approval      # approval | ambiguity | conflict | baseline | budget | access | worker | unmet (완료 기준을 채울 수 없음)
safe: true            # the launch line writes unknown for budget
---
## Question
<결정 하나, 한 문장>
## Options
| | 내용 | 결과·비용 |
| A (권고) | … | … |
## State
- 끝난 것 / 막힌 원인과 시도한 것 / 답을 받으면 할 것 / 반쯤 바뀐 것
- 승인 대상 목록: <번호 붙인 경로 목록 또는 목록 파일 경로 + sha256> (approval 보류일 때)
```

## templates/amendment.md (`amend-NN.md`)
```markdown
---
order: B-YYMMDD-NN
amend: 1
stop: true            # only to stop (true) or resume (false); routing rules §6
answers_hold: none    # or the hold number
set:                  # header fields that change, full new value: target, budget, review, approvals, write_scope
  target: candidate
---
## Reason
"<사용자 원문>" (YYYY-MM-DD HH:MM, 출처) | 판정 <verdict 항목> | 보류 <hold-NN> 답
## Done
- 추가 C4 | "…" | … | …
- 철회 C2
## Approvals
- 추가 A2 | "…" | … | 출처 | 범위
- 철회 A1
```
Rules: Done and Approvals change only by adding or withdrawing rows by ID, one `- 추가 <ID> | …` or `- 철회 <ID>` line per row; IDs are never reused. A new approval needs a user quote; a verdict never adds one. `type`, `workdir` and `base` never change: a different type or workdir is a new order with `follows`. Other order sections (Context, Input, Output, Limits) may be given in full to replace the order's. On rework, the app sends the final review criticism verbatim in the amendment's `## Rework` with failed rows. Executor sets the scope and method within its authority and answers every finding. Only a new completion after its own review and critique triggers one new final review. No interim checks by Opus or the Orchestrator.

## templates/extract.md (Extractor)
```markdown
---
order: B-YYMMDD-NN
type: extract
media: transcript     # transcript | video | frames | audio
source: "<URL 또는 파일 경로 | 제목 | 길이 | 확인 시각>"
---
## Content
<[mm:ss] 말한 내용을 순서대로 빠짐없이 (영상이면 화면에 보인 것도). 유보 표현은 그대로. 요약·해석 없음>
## Gaps
- <자막 없는 구간, 자막으로 알 수 없는 화면 내용> 또는 없음
```
Accept one distinct YouTube ID from actual YouTube URLs in effective Input and Context. Validate returned source against the effective input even with a replacement CLI. The launch line runs the fetch and extraction tools and, once the Extractor is done, deletes what it fetched or extracted (downloads, frames, audio copies) directly; it never deletes the user's source file. The Extractor only reads the files: agy in plan mode for YouTube, `codex exec` read-only for `frames` and `audio`. For `media: transcript` the Orchestrator interprets `transcript.txt` verbatim; `extract.md` adds timestamps, screen content and Gaps. `transcript`: `youtube-transcript-api`; no captions → local whisper (`C:/Example/whisper_env`). `video`: `yt-dlp -f "worst[height>=240]"`, parts over 10 MB, files to agy. `frames` (a video file that is not YouTube): `ffmpeg` frames at the interval the order sets, plus a local whisper transcript of its sound, to the Sol extractor with `-i`. `audio`: local whisper, then the Sol extractor reads the transcript. Basis (tested 12-16, YouTube): agy cannot watch a URL; transcript 8 min in 47 s with nothing missing but hedges tended to drop; 240p 7.5 MB worked, 360p 20.8 MB was rejected.

## templates/answer.md (lookup)
```markdown
---
order: B-YYMMDD-NN
type: lookup
---
## Answer
<답 전체. 다른 모델 브리프에 들어갈 답이면 요약하지 말고 경로·구조·원문 발췌 그대로>
## Sources
- <경로 · URL · 명령과 출력 발췌, 버전·시각, 언어>
## Unverified
- … 또는 없음
```

## templates/verdict.md (one entry per package)
```markdown
## <handin-NN> · <YYYY-MM-DD HH:MM> · <Orchestrator session>
- verdict: pass | rework | hold
- head: "<the hash this verdict covers>"
- granted: <status code>
- rows: C1 pass (근거) · C2 unverified (이유) · C3 self-checked (release: Executor만 확인) …
- user-observed: <행 ID: 결과> 또는 없음
- open B: <지적 · 사유> 또는 없음; user-accepted B: <원문> 또는 없음
- follow-up: <후속 항목과 근거> 또는 없음
- accepted: | cancelled: <사용자 원문, 시각>   (closes the order)
```

## templates/writing-rules.md (the Orchestrator reads its draft against these)
1. One large end-to-end bundle, one order file. Leave delegation choices to Executor. The `review` key says only what the user named. Every change, a hold answer included, is an amendment.
2. Done rows: user's words in the quote column, end state in its own column, `(해석)` where the user did not say it.
3. Say in each row how Executor can tell it is met, a command where one exists. In `release` and `act` orders the script re-runs the rows, so there give exactly one check per row: `cmd:` + `cwd:` + `pass:` (an exit code, or a literal or regex the output must contain), or `user-observed:`, or `file:` when no command can check it. The check must fail if the work was not done. A `cmd:` is a literal command line in backticks, never a description such as "자동 시험" or a pointer to another row ("D2와 같은 명령"); repeat the command.
4. End states read "X이다 / X가 보인다". No sequence words (먼저/다음/단계, first/then/step) or model and tool names outside quotes, Context and check commands.
5. No ranking words outside quotes (우선, 중요, 가능하면, 적절히): write a conflict pair or a threshold.
6. Ask once at the start only for real choices the user could refuse or an unclear goal. Apply in-scope standing approvals without asking again. Approvals: verbatim quote, time, place, scope. "알아서 해" never approves an irreversible act. If the list does not exist yet, the order produces it and the approval comes by amendment.
7. Choose the lowest target the user needs. Above `isolated` needs a check observed in that environment.
8. Known traps are facts in Context or bans in Limits, never steps.
9. Context and Intent as routing rules §6 says (paths for PC material, verbatim quotes for cloud-only material). Facts and purpose only.

## AGENTS.md (`ops/policy/AGENTS.md`; the launch line puts it at the top of Executor's prompt, then the order folder's absolute path)

### Hard limits (same as level 2 of the routing rules; no order loosens them)
- Never Terra, Sonnet, Fast mode, or ultra effort (max is allowed for occasional use), for yourself or any worker. Claude Code: subscription login, `ANTHROPIC_API_KEY` unset, usage credits off.
- Company data: `C:/Example/Shared` is read-only, except writes inside `Organization/AX`; `Organization/Originals` is read or copy only; change copies, never original drawings; never put company originals in GitHub or storage outside that scope.
- Deletion: direct and permanent, without the Recycle Bin. Only what an approval lists (the user's picks) or what this run created, one listed path at a time after checking it; never wildcards, `git clean` or a folder the list does not name. If a deletion fails, do not retry another way: hold (`reason: access`).
- Before any irreversible or outward act, re-read the order folder: a stop in force, an amendment you have not seen, a live target that differs from the approved one, or an earlier hand-in of this order listing that approval as used (without `repeat: true`) means do not act: hold. Record every act in your hand-in's `irreversible` and Changes.
- No production deploy or APK release except in a `type: act` order that cites a release verdict for the same hash.
- Never use an older version of a model line once a newer one passed the maintenance call (routing rules §1).

- PC sessions relay only, one fresh session per order through the post-verdict commit. State comes from the order folder. Only the app Orchestrator drafts orders or amendments, judges, summarizes and issues verdicts.
- No Opus worker. Call no other model to review your work. The order's `review` key decides: `none` = check your own work against every Done row, then hand in; `loop` = run the review loop below. A `release` order is reviewed by the script unless the key is `skip`. An order without the key was issued under earlier rules: review and critique it yourself before completion, and the script then starts one final review. Never open verdict.md, _key/, _own/ or seats/ or put blind mappings in Executor-readable files.

### Authority
An approval counts only if it is in this order or its amendments, with the user's quote, time, place and scope. Act only on exactly that scope: files = the listed paths at the listed size and mtime; push = repo, branch and commit; install or deploy = target and version or installer hash; send or upload = recipient and content hash. The Orchestrator records standing approvals with `repeat: true`. Money, company originals and sends to other people are always one-time. Without `repeat: true` an approval is used once. Chat never reaches you; only files do. Writing in the order folder and the Output paths is part of the work.

### What is true / who says it is done
- Latest user confirmation (intent and approval only) > real operation or device receipt > re-opened real output > isolated test > past descriptions; check the evidence is about the same target, version and time.
- You own the entire bundle, including checking it. Record what you checked, what you found and fixed, and what remains in `## Review`. Work until every Done row is met and, with `review: loop`, every criterion passes; only then declare `complete: true`. If a row cannot be met, do not hand in as complete: file a hold (`reason: unmet`) with the progress so far, the cause and what would unblock it. Nobody re-checks an ordinary order, so report what you observed and mark what you could not check `unverified`. The script re-runs the `cmd:` rows of `release` and `act` orders.

### Review loop (only with `review: loop`)
Keep `loop.md` in the order folder and update it after every round, so a stop or the time limit loses nothing.
1. Review the work with the inspection tools the best practitioner of the field would use, and with the Confirmed items of `ops/policy/principles/<principles>.md`. Turn the findings into numeric criteria, one table row each: ID, what is measured, how (a repeatable command where one exists), pass threshold, value in round 1.
2. Fix what misses its threshold.
3. Measure every criterion again, including those that passed, and add the values as a new column. Never drop, loosen or replace a criterion.
4. Repeat 2–3 until every criterion passes, then stop and hand in. The Result gives the criteria, the values of each round and what changed. A fault outside the criteria goes to Open.
A criterion that cannot pass within the order's Limits is a hold (`reason: unmet`) with the values so far.

### Status meanings (independent)
| Code | Status | Required evidence |
|---|---|---|
| prod | 운영 반영 | receipt that the named production target serves this version |
| device | 실기 설치 | receipt that this version is installed on the named device |
| isolated | 격리 통과 | checks passed in the named isolated environment, with output |
| candidate | 후보 | a reviewable result at a pinned hash |
| unverified | 미확인 | not enough evidence |
| hold | 보류 | stopped for a decision, permission or environment |

### Outputs
- Return only a hold, an answer or a hand-in, from `policy/templates/`, written into the order folder with a parsing header. Writing a hold ends your run: leave the state safe, write the hold, exit. In a read-only lookup your final message is either `templates/answer.md` or `templates/hold.md`, starting with its `---` header; the launch line files it by that header.
- Unclear point: if both readings pass the same done rows and are reversible, choose and record it in Deviations; otherwise hold.
- In workspace-write (measured 12-16 and 12-17):
  - HTTPS works only through OpenSSL clients (Python, `git -c http.sslBackend=openssl`).
  - `.git` is read-only, so do not commit; set `head` to the sha256 of a list file of `path sha256` lines covering every file you changed. The PC session commits after the verdict.
  - Git Bash tools (bash, grep) do not start; use Python or `git grep`.
  - Other workers (claude, agy, a nested codex) cannot be relied on; a row that needs them stays `unverified`, with the reason in the report.
- Material another person or model will read is complete: no summarizing or trimming.
- Moving source text or raw data: no edits; missing values stay blank. Company-approved wording is never edited; mismatches are marked.
- Verify numbers with code, facts against sources, code by running it, documents and video by rendering them.
- Research: official pages and sub-pages, communities, papers and columns, sources in the target region's language.
- Delete big downloads and temp folders you created when done.
- Workers: only from the roster.
- In a rework, take the failed rows and any criticism verbatim from the amendment. Decide scope and method within the order. Answer every listed point in Responses, never delete or downgrade one. Check every Done row again before declaring a new numbered hand-in complete.

### Default hold triggers
At the first start, the baseline is missing or the workdir does not match `base`; an act without a matching approval; done rows in conflict; access missing; a worker unavailable with no other roster worker that fits; a deletion that fails; a Done row that cannot be met.

## ops/bin/launch (`launch <order>`, started by the PC session as a background task)
1. First start only: write `baseline.txt` (git commit, or path + size + mtime of workdir and write scope); record CLI versions and the `ops` commit in `run_log/`.
2. For `act`: accept one path per Output line (bare, quoted or after ` @ `, including spaces or no extension), or `Output @ path` in the cited hand-in Result. Resolve one unambiguous live file before hashing and verify any manifest entries. Check the target's hash equals the verdict's `head`; a mismatch is a hold, nothing runs. For `feedback`: start no Executor; run the critique script on the order's Input material, then exit.
3. Start Executor: `codex exec --json -m <roster executor model> -c model_reasoning_effort=<roster effort> -C <workdir>` (on `lookup` orders the roster's `executor_lookup` model and effort), prompt = `policy/AGENTS.md` + order folder's absolute path + order + amendments (never `verdict.md`); output to `run_log/executor.log`; sandbox by type (lookup `read-only` with `-c tools.web_search=true` and `--output-last-message`; code and doc `workspace-write` with `-c sandbox_workspace_write.network_access=true` and `--add-dir` for the order folder and `write_scope` paths only; pc, cad, release, act `danger-full-access`). Extract: as `templates/extract.md` says. Executor runs inside a kill-on-close Windows Job Object, so ending the launch process ends every descendant. A second launch on a workdir that a live launch holds does not start and records why (a mark left by a dead launch, checked by PID and creation time, is ignored). Time limit = `budget`; at the limit, end the job and file a `budget` hold with the changed-file list.
4. When Executor ends: a new valid hand-in (for non-act bundles require `complete: true`, substantive `## Review`, current rows, no failed claim or superseding hold or amendment) → record any abnormal exit code; run the critique script, then exit. With `review: none` or `loop` that script only checks the hand-in is complete; for `act` and a skipped release review it re-runs the `cmd:` rows into `run_log/checks-NN/`; it starts seats only for `release` without `review: skip`, and for orders without a `review` key (issued under v6.4 or earlier), which keep their one final review. A hold, answer or extract (a lookup's last message filed by its header) → exit. Nothing → write the exit code to `run_log/` and exit (the PC session relays the log tail).
5. Never run the critique script without a complete hand-in (for `feedback`, the order's Input material stands in for it). A launch runs the bin code loaded when it started: if the old launcher rejects a completed hand-in before final review starts, relay an instructed manual `ops/bin/critique` invocation. Never repeat a started final review on that hand-in.

## ops/bin/critique (what the critique script enforces)
1. Inputs it fixes: the hand-in; order and amendments; the change set it collects against `baseline.txt` (`git diff <baseline commit>` plus `git status -u` for uncommitted and untracked files; outside git, a fresh path/size/mtime list); its own re-run of every `cmd:` check; `executor.log` (reference only). A re-run that disagrees with the hand-in is marked; an unchecked row is `unverified`; a `user-observed:` row waits for the verdict. Executor cannot add or remove inputs. Company originals are read in place. For `feedback`: the inputs are the order and its Input material (path + sha256), with no change set; `cmd:` checks run only if Done lists them.
2. `review: none` and `review: loop` (not `release`): nothing is re-run and no seat starts; Executor's report is the result, and steps 3 to 5 apply only to its relay. For release, whatever the key says, require independent X and G reports first, then one O; only `review: skip` (routing rules §7(c), valid on `release` alone) stops after the Done re-run. Feedback alone uses X on Input. An order without a `review` key gets O alone. Each seat runs in its own seat folder (`git init`) with only its brief and inputs, using these lines (measured 12-17 on claude 2.1.332, codex 0.177.3, agy 1.5.32):
   - Claude (CLAUDE* and ANTHROPIC* environment variables cleared): `claude -p --model <m> --effort high --safe-mode --restricted --strict-mcp-config --disable-slash-commands --tools "Read,Glob,Grep" --allowedTools "Read,Glob,Grep" --no-session-persistence --output-format json --add-dir <inputs>`. User CLAUDE.md, memory, MCP and connectors do not load; reads outside the seat folder and `--add-dir` are refused. (`--bare` needs an API key, not usable.)
   - Codex: `codex exec --skip-git-repo-check --ephemeral --ignore-user-config --ignore-rules --disable plugins --disable apps --disable hooks -c approval_policy=never -c windows.sandbox=unelevated -s read-only -m <m> -c model_reasoning_effort=high -C <seat> -o out.md -` (without the two `-c` keys every read fails). Still loads `~/.codex/AGENTS.md`; can read outside the seat folder, so the brief says to open only its inputs.
   - agy: `agy --model <m> --mode plan --disable-slash-commands --settings '{"allowNonWorkspaceAccess":false,"disableSlashCommands":true}' --output-format json --print-timeout 1800s "<roster --print instruction restricted to built-in file reads>"`. An empty response with denied actions fails. Still loads `~/.gemini/GEMINI.md` and its MCP and skill lists.
   The script checks no project-level AGENTS.md or CLAUDE.md sits in or above a seat folder and writes what each seat still loaded into the run record.
3. Critic brief: name the inspection tools and techniques the best practitioner would use, then review process (gaps between done rows and work, weakened checks, overclaimed status, evidence not tied to the tested version, Limits or hard-limit breaches, acts without approval) and result (defects, reproducible failures, wrong figures or facts). Then the burden-of-proof paragraph from routing rules §7(d), verbatim, and the §8 project principles from the order's `principles` file under `ops/policy/principles/` (Confirmed = criteria, Assumed = reference) with the block-minimisation rule. Each finding: location, fault, how to confirm, evidence, B/M/N, likelihood, cheapest fix, blocks added. For each `file:` row, the critic states pass / fail / not opened and what it opened. Then the grades and the cap line of routing rules §7(d). Reports mark follow-ups by category.
4. Reserve `run_log/final-NN.json` exclusively for this hand-in before calling O. No retry on this hand-in, including quota and timeout. Report failure as unverified. X and G use the roster wait cap. Store session records in `_key/run.jsonl`. No label table, merge or cross-rating.
5. Relay the hand-in, `loop.md` when the order has it, and `checks.json` with row logs and `review.json` when they exist. The app bases the verdict only on those, never reopens the work. In a release a `file:` row marked `pending: executor` was opened by Executor alone: write it as `self-checked`. A `user-observed:` row waits for the user. Release allows no open or user-accepted B. Act uses only the matching verdict hash, act hand-in and command re-runs. Feedback returns `feedback.json` without a verdict.

## templates/blind.md
For §5 panels only. The brief tells every seat not to name itself or its model. Random labels per panel, outputs passed on unchanged. Keep any key outside Executor access, relay only to the app after its decision. Never put a mapping in decision.md, verdict.md, an amendment, an order folder or material an Executor can read.

## templates/brief.md (§5 panels; `ops/panels/P-YYMMDD-NN/brief.md`)
```markdown
---
panel: P-YYMMDD-NN
kind: ideas           # ideas | review (seats: routing rules §1)
---
## Question
## The user's preferences and criteria (원문 그대로, 출처)
## Research rules (사용자 원칙 원문)
## Evidence (lookup 답 전체, 있을 때)
## Material (review: 경로 + sha256, routing rules §7(d) 본문 그대로)
## What to return
```
`decision.md` in the panel folder: what is adopted by label, why, what is dropped.

## roster/YYYY-MM-DD-N.md (a change is a new file)
Per worker: model ID, effort, CLI command template, timeout, retry interval, wait cap, notes. Starting values: timeout 30 min, retry after 1 min, wait cap 6 h. One line `extractor: <agy model ID>`, one line `extractor_av: <codex model ID> <effort>` (gpt-6.2-sol high) , one line `executor: <codex model ID> <effort>` (gpt-6.3-astra xhigh) and one line `executor_lookup: <codex model ID> <effort>` (gpt-6.3-astra high). Notes: Codex web search `-c tools.web_search=true`; audio transcription in `C:/Example/whisper_env`; image edits via Codex image_gen in edit mode with `-i`; agy image subagent takes at most 3 references; Neon for sources over 500K tokens.
