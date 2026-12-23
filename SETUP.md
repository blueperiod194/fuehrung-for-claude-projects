# Local settings for v6.4

[English](README.md) · [한국어](README.ko.md) · [日本語](README.ja.md)

The self-test uses the examples as shipped. For live use, edit only a private copy. The values below are literal examples or placeholders. The launcher does not expand them.

자체 시험은 기본값으로 실행합니다. 실사용 전에는 비공개 사본에서 같은 항목을 모두 바꾸세요. 아래 값은 자동으로 치환되지 않습니다.

テストは初期値のまま実行できます。実運用の前に非公開のコピーで同じ項目をすべて置き換えてください。以下の値は自動展開されません。

## Replacement list · 치환 목록 · 置換箇所

| Public value | Where it appears | What to set |
|---|---|---|
| `<PC_NAME>` | [Rules](policy/instructions_v6_4.md) §1 and [roster](policy/roster/2026-12-23-1.md) | PC running Claude Code Remote Control and Codex CLI |
| `C:/Example/ops` or `C:\Example\ops` | Rules §9 and [kit](policy/order_kit_v6_4.md) heading | Root of your private local Git clone. Scripts derive it from their location. |
| `<DRIVE_ROOT>` and `<TRANSFER_FOLDER>` | Rules §§2 and 6 | Local Google Drive root and the designated transfer folder. Keep the per-job subfolder, 64 KB threshold, size and SHA-256 checks. |
| `C:/Example/Shared` | Rules §§3 and 6, kit, [AGENTS.md](policy/AGENTS.md), [order form](policy/templates/order.md), [common.py](bin/common.py) | Absolute protected root, read-only by default. Set `SHARED` to the resolved path. |
| `Organization/AX` | Rules §3, kit, AGENTS.md and common.py | The **only** writable subtree under that root. Set `AX` relative to `SHARED`. Keep the abbreviated AX references in §6 and the order form consistent. |
| `Organization/Originals` | Rules §3, kit and AGENTS.md | Read or copy only. Keep it outside AX and edit working copies only. The original-files rule also covers review and transfer. |
| `C:/Example/whisper_env` | Kit, roster and [PC guide](bin/README.md) | Optional local Whisper environment beside `ops`. [Media code](bin/media.py) looks for `Scripts/python.exe` there. The kit lists the tools for each media route. |
| `아직 없음` | Rules §8 and [general.md](policy/principles/general.md) | Empty project slot. The public file comes from the general instructions. No private principles are included. |

Keep the embedded AGENTS.md and order template in the kit byte-for-byte consistent with their standalone files (UTF-8, LF). The suite checks this. Keep model IDs and CLI lines in the roster. Under §9 the weekly project task checks availability, the user edits §1 and the app records an approved roster change in a new dated file.

## Using the private copy

- For a project with custom principles, keep the whole §8 slot in `policy/principles/<project>.md`. Use the filename stem in the order's `principles` field. `general` reads the supplied empty slot. `none` omits it. Only red lines go into Limits.
- After the app issues a lookup order, the new PC session saves it as `orders/B-YYMMDD-NN/order.md` under the private clone. Substitute the issued ID in the preview below. The workdir in the header must exist. This prints arguments only. It does not verify approvals, hashes, login or model availability.

```powershell
python -B bin/launch orders/B-YYMMDD-NN --dry-run
```

- Keep the kit separate from your target workdir. See the [launcher](bin/launch), [review entry point](bin/critique) and [PC guide](bin/README.md) for execution and stop handling. Running `tests/fixture.py smoke` directly uses live seats. Use the README test command for an offline trial.
- If a later `act` will verify a multi-file result by SHA-256, name **one manifest** in the producing order's `## Output` and the hand-in's `## Result`. For example, use `- Output @ files-02.sha256` in both. Put descriptions elsewhere. The launcher treats every non-comment line in the effective Output section of the **earlier** order as a path. Changing only the later order cannot fix a mismatch. Each manifest line contains a workdir-relative path, a space and the file's SHA-256. The hand-in's `head` is the SHA-256 of the manifest itself.

## Changes in v6.4

- **Effort.** Every gpt-6.3-astra seat runs at **xhigh**, except Executor on `lookup` orders, which runs at **high**. The roster adds an `executor_lookup` line and the launcher reads it for lookup orders. A roster without that line falls back to `executor`.
- **Banned effort.** Only **ultra** stays banned. **max** is allowed for occasional use.
- **Files.** The instructions, kit and scenarios are renamed to `_v6_4`, and the roster snapshot is `2026-12-23-1.md`. All other rules are unchanged from v6.3.

## Differences from the local kit

### Roster corrections

The local roster still reflects earlier seat assignments. The table distinguishes corrections to stale text from privacy edits. Line numbers refer to the [published roster](policy/roster/2026-12-23-1.md).

| Lines | Kind | Original → published and why |
|---|---|---|
| 1, 3–4 | Reference corrections | The title matches the filename and the source points to the included v6.4 instructions. The next-file example uses `YYYY-MM-DD-N.md` because the old example already names this snapshot. The local measurement report link is private and was omitted. |
| 22 | Effort correction | The source roster says **high** for the PC session. The final decision in §1 sets **medium** for this relay, which has no CLI command. The public roster follows §1. The Orchestrator and final reviewer remain high. |
| 23, 44, 50, 79 | Privacy edits | Use the PC and Whisper placeholders above. Omit machine-specific configuration sizes and the local integration name. Keep the warnings about which files and lists still load. |
| 47 | Role reference correction | The old heading referred to §7(a). Sections 1 and 7(c) assign Critic G to release review. |
| 55–56 | Role and effort correction | The old entry used high for critique and medium otherwise. Section 7(a) has no Merger. The role and CLI example now both use `medium` for §5 panels. We kept the original roster's fresh-session requirement. |
| Critic O, Critic G sections | Local overrides not published | The local roster may carry temporary overrides, such as another model in the Critic O seat or dropping Critic G on a quota error. The public roster follows §1. |

The [§1 seat table](policy/instructions_v6_4.md) sets the Merger's effort and scope.

```text
| Merger | gpt-6.2-sol (medium) | §5 panels only | wait |
```

Only the Merger CLI example changed. All other command templates, model IDs, extraction settings, timeouts, retries and wait caps are unchanged.

### Other files

- **Rules and kit.** In addition to the replacements above, we removed dates attached to personal decisions and the private isolation report path. The comment in `bin/common.py` identifies the two example paths to configure. The order template and AGENTS.md use the same protected paths as their embedded copies. The general principles file is §8 with its empty value filled in.
- **[Scenarios](policy/scenarios_v6_4.md).** The 15 expected outcomes are unchanged. We removed dates from the source column and a reference to a private principle. Case 4 uses an unspecified disk-space target to avoid disclosing local storage details.
- **[PC guide](bin/README.md).** PowerShell examples invoke Python directly so the extensionless scripts work on Windows without a file association. Choose the interpreter with the required packages. The guide uses a generic name for the protected folder and `../ops-test` for evidence. Repeated test commands and a verification command tied to a private hand-in were omitted. The remaining examples were renumbered and the live-seat warning was added to distinguish the standalone smoke test from the offline suite.
- **Tests and checkout.** Only the test helper in [fixture.py](tests/fixture.py) substitutes `uncommitted test kit` when the kit has no Git HEAD. This lets the tests run from an archive or before the first commit. Live runs still read the kit's Git HEAD. [Git attributes](.gitattributes) request LF checkouts to preserve byte comparisons on Windows.
- **Scope.** This distribution includes the v6.4 policy and the latest roster. It omits the superseded v6.2 and v6.3 instructions, kit and scenarios, the earlier roster and the empty-directory marker in `bin/`. The three READMEs, this guide and the MIT license are publication files. Run records and private principles stay outside the distribution.
