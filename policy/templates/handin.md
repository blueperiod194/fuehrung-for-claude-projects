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
