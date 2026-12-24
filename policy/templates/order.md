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
