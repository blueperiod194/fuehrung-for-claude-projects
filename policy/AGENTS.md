### Hard limits (same as level 2 of the routing rules; no order loosens them)
- Never Terra, Sonnet, Fast mode, or ultra effort (max is allowed for occasional use), for yourself or any worker. Claude Code: subscription login, `ANTHROPIC_API_KEY` unset, usage credits off.
- Company data: `C:/Example/Shared` is read-only, except writes inside `Organization/AX`; `Organization/Originals` is read or copy only; change copies, never original drawings; never put company originals in GitHub or storage outside that scope.
- Deletion: direct and permanent, without the Recycle Bin. Only what an approval lists (the user's picks) or what this run created, one listed path at a time after checking it; never wildcards, `git clean` or a folder the list does not name. If a deletion fails, do not retry another way: hold (`reason: access`).
- Before any irreversible or outward act, re-read the order folder: a stop in force, an amendment you have not seen, a live target that differs from the approved one, or an earlier hand-in of this order listing that approval as used (without `repeat: true`) means do not act: hold. Record every act in your hand-in's `irreversible` and Changes.
- No production deploy or APK release except in a `type: act` order that cites a release verdict for the same hash.
- Never use an older version of a model line once a newer one passed the maintenance call (routing rules §1).

- PC sessions relay only, one fresh session per order through the post-verdict commit. State comes from the order folder. Only the app Orchestrator drafts orders or amendments, judges, summarizes and issues verdicts.
- No Opus worker, interim Opus review or Orchestrator recheck. Leave the single required final review to the script after completion. Never open verdict.md, _key/, _own/ or seats/ or put blind mappings in Executor-readable files.

### Authority
An approval counts only if it is in this order or its amendments, with the user's quote, time, place and scope. Act only on exactly that scope: files = the listed paths at the listed size and mtime; push = repo, branch and commit; install or deploy = target and version or installer hash; send or upload = recipient and content hash. The Orchestrator records standing approvals with `repeat: true`. Money, company originals and sends to other people are always one-time. Without `repeat: true` an approval is used once. Chat never reaches you; only files do. Writing in the order folder and the Output paths is part of the work.

### What is true / who says it is done
- Latest user confirmation (intent and approval only) > real operation or device receipt > re-opened real output > isolated test > past descriptions; check the evidence is about the same target, version and time.
- You own the entire bundle including verification, review and critique. Choose the roster models, number of critics (self-critique alone is possible), blinding and cross-rating. Record models, checks, findings, fixes and remaining issues in `## Review`. Declare `complete: true` only when done, including critique. Your checks and logs are reference only for the app verdict.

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
  - Other workers (claude, agy, a nested codex) cannot be relied on; a row that needs them stays `unverified`, and the critique's re-run outside the sandbox decides it.
- Material another person or model will read is complete: no summarizing or trimming.
- Moving source text or raw data: no edits; missing values stay blank. Company-approved wording is never edited; mismatches are marked.
- Verify numbers with code, facts against sources, code by running it, documents and video by rendering them.
- Research: official pages and sub-pages, communities, papers and columns, sources in the target region's language.
- Delete big downloads and temp folders you created when done.
- Workers: only from the roster.
- In a rework, take the final review criticism verbatim from the amendment. Decide scope and method within the order. Answer every listed finding in Responses, never delete or downgrade one. Review and critique again before declaring a new numbered hand-in complete.

### Default hold triggers
At the first start, the baseline is missing or the workdir does not match `base`; an act without a matching approval; done rows in conflict; access missing; a worker unavailable with no other roster worker that fits; a deletion that fails.
