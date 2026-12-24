[English](README.md) · [한국어](README.ko.md) · [日本語](README.ja.md)

# Führung for Claude Projects

Führung is German for “leadership” or “command.” The repository name spells it `fuehrung`, using `ue` for `ü` in ASCII. This repository contains routing rules v6.6, which draw on the principles of mission command.

Give a Claude Project a goal, and Codex CLI takes on the whole job on Windows. It works until the criteria written before the start are met, then reports back. This repository includes the [routing rules](policy/instructions_v6_6.md), [order kit](policy/order_kit_v6_6.md) and a local test suite.

## Claude Projects (public beta, December 2026)

In one ongoing conversation, Claude coordinates related tasks and starts a thread for each.

Führung uses the coordinator conversation to issue orders and a fresh Remote Control thread on your PC to relay each order and its results. The order kit goes in project files, lasting decisions go in project memory, and a scheduled task runs weekly maintenance checks.

Look for **Projects** in the sidebar at claude.ai/code or in the desktop app’s Code tab.

### Pros

- Send bug reports and task lists to one conversation. Threads run in parallel, and you can check their progress and guide them from your phone.
- Set project instructions once. Every new thread starts with them.
- **Overview** shows which threads have finished, which need your input and which pull requests are ready for review.
- **Project memory** stores Claude’s notes on requirements, decisions and pitfalls as files. Claude follows saved preferences as instructions in later cloud threads.

### Cons

- **Usage limits.** You reach your usage limits sooner with a project than with a single session, especially on Pro. Each thread is a full session, and the coordinator also uses tokens.
- **Preferences saved in project memory** aren’t enforced settings.
- **Cloud threads** read the project memory index (`MEMORY.md`) at startup. They don’t use your PC’s Claude Code setup.
- **Local threads** can use your PC’s files and tools. They start without loading project memory files and run only while the PC is awake and Remote Control is on.
- **Public beta.** Access is rolling out gradually on Pro, Max and Ultra. If **Projects** is missing, [join the waitlist](https://claude.com/form/projects). On Team and Enterprise, ask an Owner to enable Projects if it’s missing.

[Official guide](https://code.claude.com/docs/en/claude-projects)

## Quick start

### Try it without a model account

Use Windows, Git and Python 3.14 with PyYAML, psutil and pywin32. In PowerShell, from the repository root, install any missing packages and run the test.

```powershell
python -m pip install PyYAML psutil pywin32
python -B tests/test_ops.py ../ops-test
```

The [test suite](tests/test_ops.py) substitutes local programs for the model CLIs and their version checks. It creates small Git repositories and keeps evidence under a new subfolder of `../ops-test`. Choose a writable location with no `AGENTS.md` or `CLAUDE.md` in it or its parents. Look for **OK** and exit code **0**. One test deliberately submits a wrong answer and checks that the independent rerun catches it.

### Connect a Claude Project

1. **PC kit.** Keep a private local Git clone at `C:/Example/ops` or your equivalent. The folder named `ops` in the rules is the repository root. Keep it and its parents free of project-level instructions. Keep [AGENTS.md](policy/AGENTS.md) inside `policy/`. Orders and logs can contain private material. Never push a working copy with those records to a public remote.
2. **Access.** The full setup uses Claude Projects, Claude Code Remote Control (`claude`), Codex CLI (`codex`) and `agy`. Use a Claude subscription login with usage credits off and `ANTHROPIC_API_KEY` unset. Sign in to the other CLIs with access to the [listed models](policy/roster/2026-12-24-1.md). Check access under §9 before relying on a model. The roster is a snapshot.
3. **Local values.** Follow the [replacement list](SETUP.md) before live work. Set the PC name, paths, protected data boundaries and Google Drive transfer folder consistently. The example paths cannot protect your actual files.
4. **Project.** Paste the full customized [instructions](policy/instructions_v6_6.md) into the Claude Project instructions. With no special principles, put `아직 없음` in the §8 slot. Add the [kit](policy/order_kit_v6_6.md), [scenarios](policy/scenarios_v6_6.md) and roster as project files. The supplied workflow uses Korean for replies and order content.
5. **First order.** Ask the app to prepare a read-only lookup in a disposable workspace using the [order template](policy/templates/order.md). A fresh PC session saves the issued files unchanged. Follow the [PC guide in Korean](bin/README.md) to preview the arguments with `--dry-run` before launching. A live launch can call paid services. Check every Done command in advance because it runs with PC permissions. The `pc`, `cad`, `release` and `act` routes grant full access.

## Why this exists and who it helps

It started with a practical split. Opus planned the work, and Codex CLI carried it out on the PC. The aim was to make a limited Claude allowance last longer. As reviews expanded to several models and rounds, research took longer. Long PC sessions repeatedly read the same context and sometimes took over decisions that belonged in the app.

This is for people who move work between project threads and local tools, especially when a job spans several files or sessions.

For example, imagine adding attachments to a quote request form. You could ask for PDF support and require the existing form to keep working without an attachment. The executor chooses how to implement it, submits the form both ways in a test environment, checks the saved requests and reports what it saw.

## How v6.6 delegates

The idea is **mission command (Auftragstaktik)**. Share intent, the end state and constraints. The person or agent doing the work chooses the method.

| Where | What that means here |
|---|---|
| §§2 and 6 | The app Orchestrator records the user's words, environment and current state in Context. Intent covers purpose, success and trade-offs. Limits sets boundaries. Each Done row says how to tell it is met. |
| §§1–3 | The app and its agents communicate only by written orders and reports. One fresh PC session relays the files for one order, and the order folder holds state. Astra chooses the approach and any permitted helpers. It works until every Done row is met. If one cannot be met, it stops and reports the progress and the cause. |
| §§5 and 7 | An ordinary job ends with Astra's report. No other model reviews it unless you name a review in your prompt. Before a release, the script reruns the Done commands, X and G report independently, and one fresh Opus gives the final review. Acting on a passed result requires a separate approved order tied to its hash. |

Each component needs a user request, a hard limit or an observed failure to justify it. For example, a stop once left a descendant running. The launcher now groups processes in a Windows Job Object.

## Reviews you can ask for

Say the name in your prompt. The order files and the workflow are in Korean, and any wording that plainly means the same works.

| Say | What happens |
|---|---|
| Nothing | Astra checks its own work and reports. Rows it could not check are shown as unverified. |
| **Loop feedback** (루프식 피드백) | Astra reviews the work once and turns the findings into numeric criteria. It fixes, measures the same criteria again, and repeats until all of them pass. Then it stops and reports the values of each round. |
| **Multi-model ideas** (다중 모델 발상) | Opus, Astra, Fable and Carbon answer the same brief in separate CLI processes. The newest Opus combines the answers and applies what it adopts. |
| **Multi-model review** (다중 모델 검토) | The same, for reviewing existing material, with Neon in Carbon's seat. |

## What changed in v6.6

| Change | Why |
|---|---|
| Every Opus seat moves from 5.5 to 5.6. | The rules move to a newer version of a model once a test call to it passes, and this one passed. |
| No review is attached to ordinary jobs. Loop feedback and the multi-model modes run only when you name them. | The user should choose in the prompt which review a job gets. |
| The app and its agents communicate only by orders and reports. The script no longer reruns the Done commands of ordinary jobs. | Ordinary jobs do not need strict acceptance checks. It is enough to work until the criteria are met, or report the progress and the cause. |
| The review before a deployment or app release stays, with two exceptions: a build that must be used right away, and a build that will be replaced at once because feedback came in while it was being made. | In both cases the review can wait for the next build. |

The trade-off is that an ordinary "done" is now Astra's own report. The last three reasons are the maintainer's judgment, not measured results.

<details>
<summary>Changes in v6.4</summary>

| Change | Why |
|---|---|
| Every gpt-6.3-astra seat (Executor, critics and panel seats) runs at xhigh. | Executing and critiquing work depend on thinking deeply. |
| Executor on `lookup` orders runs at high. | For lookups, speed matters more. |
| Only ultra effort stays banned. max is allowed for occasional use. | Some cases need the much stronger performance of max. This is the maintainer's judgment, not a measured result. |

</details>

File-level changes are listed in [SETUP.md](SETUP.md#changes-in-v66).

## What has been tested

- **Isolated** — All 58 tests of v6.6 passed on Windows with fake CLIs. Three real bundles also received pass verdicts in the original workflow. Those runs do not verify a new installation.
- **Act orders** — Real `type: act` orders in the original workflow published this repository, renamed it and pushed its README updates. Each received a pass verdict.
- **Initial failures** — Stop and Same workdir led to the Job Object and a per-workdir lock.
- **Unresolved (§10)** — The 3-hour and 6-hour dummy runs finished, but the background waiter disappeared twice when Claude Code restarted. Long wake remains open, including the 9-hour check.
- **Untested** — Remote Control disconnect, power management, reboot recovery and live seat isolation.

[MIT License](LICENSE)
