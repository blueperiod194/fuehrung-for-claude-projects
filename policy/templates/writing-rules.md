1. One large end-to-end bundle, one order file. Leave review and delegation choices to Executor. Every change, a hold answer included, is an amendment.
2. Done rows: user's words in the quote column, end state in its own column, `(해석)` where the user did not say it.
3. One check per row: `cmd:` + `cwd:` + `pass:` (an exit code, or a literal or regex the output must contain), or `file:`, or `user-observed:`. The check must fail if the work was not done. A `cmd:` is a literal command line in backticks, never a description such as "자동 시험" or a pointer to another row ("D2와 같은 명령"); repeat the command.
4. End states read "X이다 / X가 보인다". No sequence words (먼저/다음/단계, first/then/step) or model and tool names outside quotes, Context and check commands.
5. No ranking words outside quotes (우선, 중요, 가능하면, 적절히): write a conflict pair or a threshold.
6. Ask once at the start only for real choices the user could refuse or an unclear goal. Apply in-scope standing approvals without asking again. Approvals: verbatim quote, time, place, scope. "알아서 해" never approves an irreversible act. If the list does not exist yet, the order produces it and the approval comes by amendment.
7. Choose the lowest target the user needs. Above `isolated` needs a check observed in that environment.
8. Known traps are facts in Context or bans in Limits, never steps.
9. Context and Intent as routing rules §6 says (paths for PC material, verbatim quotes for cloud-only material). Facts and purpose only.
