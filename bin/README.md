# PC 세션에서 명령서 한 건 실행하기

PC의 비공개 로컬 저장소 `ops`에서 실행한다. Windows Python 3.14, PyYAML, psutil, pywin32, Git과 명단에 적힌 CLI를 사용한다. Python 경로가 여러 개면 위 패키지가 설치된 인터프리터를 쓴다. 모델, effort, 비판용 CLI 인자와 대기 시간은 `policy/roster/YYYY-MM-DD-N.md` 중 날짜와 번호가 가장 큰 파일에서 읽는다. PC 세션은 Claude 구독 로그인과 사용 크레딧 꺼짐을 확인한 상태에서 시작한다. 자식 환경에서 CLAUDE 및 ANTHROPIC으로 시작하는 변수를 제거한다.

주문 하나마다 새 PC 세션을 연다. 상태는 주문 폴더에서 읽는다. 앱에서 보낸 파일과 지시를 그대로 전달·실행하고 판정 뒤 커밋까지 마치면 세션을 닫는다. 주문과 개정 작성, 판단, 요약, 판정은 앱 오케스트레이터만 한다.

## 실행

실제로 발행한 명령 폴더를 지정한다. 먼저 인자만 보려면 아래 첫 줄을 실행한다. `--dry-run`은 명령서와 명단만 읽는다. 기준선 작성, 승인·해시 대조, 실행은 하지 않는다.

```powershell
python -B bin/launch orders/B-YYMMDD-NN --dry-run
python -B bin/launch orders/B-YYMMDD-NN
```

PowerShell에서는 `python -B bin/launch orders/B-YYMMDD-NN`과 `python -B bin/critique orders/B-YYMMDD-NN`을 쓴다. PC 세션의 백그라운드 작업에 아래 한 줄을 등록한다. 실행한 Python이 직접 Windows PID와 생성 시각을 기록한다. PC 세션은 그 종료 코드를 받는다.

```powershell
python -B bin/launch orders/B-YYMMDD-NN
```

## v6.6 명령서 작성

`policy/templates/order.md`의 나머지 칸은 유지한다. 헤더의 `review`는 `none`(기본) 또는 사용자가 루프식 피드백을 말했을 때 `loop`다. 둘 다 Executor의 완료 인계가 곧 결과다. 재실행도 검토 좌석도 없다. 완료 기준을 채울 수 없으면 Executor가 `reason: unmet` 보류에 진행 상황과 원인을 적는다. `loop`는 주문 폴더에 `loop.md`가 있어야 완료로 받는다. `release`는 이 값과 관계없이 X, G, O 검토를 거치고 `skip`일 때만 재실행으로 끝난다. `review`가 없는 주문은 v6.4 이하 방식대로 Opus 종말 검토 한 번을 거친다. 검토 좌석이 있는 주문은 헤더의 `principles: general`로 `policy/principles/general.md` 전체를 브리프에 넣는다. 다른 프로젝트는 확장자를 뺀 파일명을 지정한다. `principles: none`이면 원칙 칸을 생략한다. 이름이 잘못됐거나 파일이 없으면 비판 좌석을 시작하지 않고 `run_log/errors.log`에 이유를 남긴다. 입증 책임과 등급, 개수 제한, 설계 규칙은 `policy/instructions_v6_6.md`에서 가져온다.

### 피드백만 요청할 때

헤더에 `type: feedback`, `target: none`, `media: none`, `write_scope: []`을 쓴다. Context에 사용자 요청을 원문으로 적고 Input에는 파일마다 한 줄씩 경로와 SHA-256 64자리를 적는다. 아래 해시는 실제 파일의 해시로 바꾼다. 상대 경로의 기준은 `workdir`이다.

```markdown
## Input
- "기획 초안.md" · sha256: "<64자리 해시>"
- "자료/비교표.csv" · sha256: "<64자리 해시>"
```

`bin/launch`는 실행 에이전트 없이 `bin/critique`를 호출한다. 현재 Input 전체를 검증하고 `inputs/material.json`과 파일 사본의 해시를 대조한다. 불일치하면 검사와 좌석 호출 전에 중단한다. 보호된 공유 폴더 파일은 격리 좌석에 복사하지 않으므로 이 방식에서 거부한다. Done의 `cmd:` 행만 실행한다. 변경 내역과 실행기 로그는 넣지 않는다. 첫 결과는 `critique-01/`에 남고 인계본과 판정은 없다. 같은 자료를 다시 비판할 때는 `bin/critique`를 직접 실행한다.

### 영상과 음성 추출

`type: extract`, `target: none`을 쓴다. 개정본의 Context와 Input은 각각 앞선 같은 절 전체를 대체한다.

- YouTube는 URL 하나를 넣는다. `media: transcript`는 youtube-transcript-api로 자막을 받고 자막이 없으면 yt-dlp와 로컬 Whisper를 쓴다. 추출에 실패하면 다음 실행에서 `run_log/transcript.log`의 영상 ID와 자막 해시가 일치할 때만 `transcript.txt`를 재사용한다. `media: video`는 yt-dlp로 받아 10 MB를 넘으면 ffprobe와 ffmpeg로 나눈다. 두 유형은 명단의 `extractor`를 쓴다.
- 로컬 영상은 `media: frames`로 지정하고 아래처럼 원본 하나와 프레임 간격을 초 단위 양수로 쓴다. ffprobe로 길이를 확인하고 ffmpeg로 0초부터 해당 간격의 프레임을 만든다. 음성 파일은 `media: audio`로 지정하고 `interval` 줄을 생략한다.

```markdown
## Input
- source: "자료/현장 영상.mp4"
- interval: 5s
```

두 로컬 유형 모두 `C:/Example/whisper_env/Scripts/python.exe`의 Whisper가 원본에서 직접 받아쓴다. 명단 `extractor_av`의 모델과 effort로 `codex exec -s read-only`를 실행해 받아쓰기와 영상의 경우 `-i`로 전달한 프레임을 읽힌다. 사용자 원본은 삭제 목록에 넣지 않는다.

추출을 마치거나 도중에 오류가 나면 이번 실행에서 새로 만든 다운로드, 분할 영상, 프레임, 임시 받아쓰기 파일만 한 경로씩 검사하고 바로 지운다. 성공한 경로는 `run_log/delete.log`에 남긴다. 검사나 삭제가 실패하면 재시도 없이 `reason: access` 보류에 남은 경로를 적는다. 외부 강제 중지는 정리 코드를 실행하지 못할 수 있다. 헤더의 주문 번호·유형·미디어와 `source`의 첫 항목(로컬 원본 경로 또는 YouTube 영상 ID)이 입력과 일치하고 정리를 끝낸 뒤 `extract.md`를 새로 쓴다.

## 중지와 재개

중지 개정본을 받으면 ops에서 아래처럼 해당 주문의 `run_log/launch.jsonl`을 읽는다. 마지막 `event=launch`의 `workdir`, `pid`, `created`(UTC)를 중지할 실행과 대조한다. 다른 실행이거나 이미 끝났으면 중지 명령을 보내지 않는다.

```powershell
$d = 'orders/B-YYMMDD-NN'
$entry = Get-Content -Encoding UTF8 "$d/run_log/launch.jsonl" | Where-Object { ($_ | ConvertFrom-Json).event -eq 'launch' } | Select-Object -Last 1
$run = $entry | ConvertFrom-Json
$stamp = [regex]::Match($entry, '"created": "([^"]+)"').Groups[1].Value
$entry
```

대조한 뒤 같은 PowerShell 창에서 실행한다. PowerShell의 날짜 자동 변환을 피하려고 생성 시각은 JSON 원문에서 가져온다.

```powershell
python -B bin/winrun.py $d $run.pid $stamp
```

중지 명령은 해당 주문의 마지막 실행 기록, Windows 프로세스 생성 시각, launch 명령 경로와 주문 폴더를 대조한다. 같은 프로세스 핸들로 launch를 종료하고 종료를 확인한 뒤 `external-stop`을 기록한다. 확인이 안 되면 오류로 끝난다. PID만 보고 종료하지 않는다. 강제 종료 시 launch 자체는 보류 파일을 쓸 수 없다. 이때 예산 보류를 기다리지 말고 중지 명령의 종료 코드 0과 중지 기록을 확인한다.

launch가 첫 자식을 만들기 전 Windows Job Object에 들어간다. launch가 강제 종료되면 그 작업에 속한 자손도 종료된다. 예산이 끝나면 실행기용 내부 Job Object를 닫고 launch가 변경 목록과 보류를 쓴다. 콘솔 Ctrl-C는 예산 보류로 바꾸지 않는다. 같은 작업 폴더의 두 번째 launch는 기준선 작성 전에 종료한다. 정규화한 절대 경로별로 Windows 뮤텍스를 쓰며 프로세스가 죽으면 자동 해제된다. 이전 PID 기록은 시작을 막지 않는다.

중지 상태는 `stop: false` 개정까지 유지된다. 다른 개정도 실행 중이면 해당 실행을 끝내고 다시 시작한다. 첫 기준선을 유지하고 개정 후 `bin/launch`로 다시 시작한다. `bin/critique` 수동 실행은 완료 인계 후 종말 검토를 아직 시작하지 못한 경우에만 쓴다.

| 종료 코드 | PC 세션이 확인할 것 |
|---|---|
| 0 | 답변, 추출, 비판 패키지, 완료 인계 또는 완료 행 재실행(act, release) 완료. 통과 여부는 판정자가 결정한다. |
| 2 | 헤더·중지·격리·실행 오류. stderr와 `run_log/errors.log`를 확인한다. |
| 3 | `hold-NN.md`가 생겼다. budget이면 안전 상태가 unknown이다. |
| 4 | 새 결과 없음. 실행기의 실제 종료 코드와 로그 끝 50줄을 전달한다. |
| 5 | 좌석 대기 한도 또는 Opus 호출 실패. `run_log/final-NN.json`이 생긴 인계에는 다시 호출하지 않는다. |
| 6 | 같은 작업 폴더에서 이미 실행 중이다. 두 번째 주문의 `run_log/launch.jsonl`에 `busy`가 남는다. |
| 130 | 위 중지 명령으로 launch를 강제 종료했다. |

## 파일과 확인 방법

- 명령서는 `policy/templates/order.md` 형식으로 쓴다. `budget`은 `30s`, `20min`, `3h`처럼 적는다. 개정은 번호순으로 읽는다. 첫 시작의 `baseline.txt`에는 Git 커밋과 저장소 밖 쓰기 범위의 파일 목록이 남는다. Git 밖에서는 작업 폴더도 경로, 크기, 수정 시각으로 비교한다. 범위에서 빠진 파일도 원래 기록과 비교하고, 새 범위에 처음 보이는 파일은 unverified로 분리한다. 새 인계본은 유효한 Done ID를 모두 포함해야 한다. act를 뺀 주문은 Executor가 자체 점검까지 마치고 `complete: true` 및 `## Review`를 작성해야 한다. 실패 행, 후속 개정이나 보류가 있으면 재실행과 검토를 시작하지 않는다.
- `run_log/versions.txt`에 정책 커밋과 CLI 버전(가짜 실행기에도 기록), `launch.jsonl`에 시작 시각·인자·교체 여부·실제 종료 결과, `executor.log`에 실행기 출력이 쌓인다. CLI 실행 오류와 버전 형식이 아닌 출력은 `error`로 구분하고 다음 시작 때 버전이 없는 CLI만 다시 조회한다. 기존 답변과 추출은 덮어쓰지 않는다. 조회의 마지막 메시지가 보류라면 헤더 번호로 옮긴다. 형식이 잘못된 새 답은 `run_log/invalid-answer-*.md`에 보존하므로 다시 시작할 수 있다.
- `act`는 `follows: "B-YYMMDD-NN verdict YYYY-MM-DD head <전체 해시> approval A1"`로 앞 주문의 마지막 통과 판정을 가리킨다. 40자리면 workdir의 HEAD와 비교한다. 64자리면 앞 주문의 판정이 지정한 인계본의 주문 번호·인계 번호·head를 확인한다. 그 인계본의 Output 절에 `- "설명" @ 경로` 또는 경로만 한 줄에 쓴다. 표준 인계본의 Result 절에서는 `- Output @ 경로`만 인정한다. 경로는 백틱이나 큰따옴표로 감싸도 된다. 일반 참고 경로와 Changes는 제외한다. 앞 주문·개정의 최종 Output은 일치 여부만 확인한다. 인계본에 선언이 없으면 보류한다. 상대 경로의 기준은 앞 주문의 workdir과 앞 주문 폴더다. 해시 비교 전에 실제 대상이 하나로 정해져야 한다. `.sha256` 목록이면 파일 자체와 각 `경로 sha256` 행의 실제 파일도 대조한다. 누락·모호함·불일치는 보류한다. 승인 문구에서 경로를 추측하지 않는다. 실행기는 실제 행동 직전에 주문·개정·이전 인계본을 다시 읽고 목록의 실제 항목, 승인 범위와 사용 여부, 운영 배포·APK 출시의 동일 해시 release 판정을 확인한다. 인계 후 `run_log/checks-NN/`에 재검사만 남긴다.
  64자리 head가 파일 목록의 SHA-256인 `code` 주문은 명령서와 인계본의 Output 모두 목록 파일을 가리키게 쓴다(예시 `- Output @ files-02.sha256`).
- `critique-NN/inputs/`에 명령서, 개정본, 인계본, 기준선, 변경 내역, `checks.json`, 행별 출력과 참고용 실행기 로그가 있다. `inputs.txt`는 파일별 SHA-256이다. 명령은 발행한 Done 행에서만 가져온다. 재검사는 PC 권한으로 실행되므로 읽기나 격리 시험용 명령만 쓴다. 실제 행동, 유료 호출, 승인 한 번을 다시 쓰는 명령은 넣지 않는다.
- code 주문에서 Git diff에 없는 새 파일은 로컬 Git 안의 명시된 `write_scope`에서만 수집한다. `untracked.json`으로 입력 파일명과 원래 경로를 대조한다. 주문 폴더를 포함하는 범위, 보호된 공유 폴더, 숨김 경로, 비공개 폴더, 링크, 일부 인증 관련 파일명은 이 수집에서 제외한다. 쓰기 범위에는 비밀값과 회사 원본이 없는 출력 경로만 지정한다.
- 확인 칸은 `cmd: python -B tests/example.py · cwd: . · pass: exit 0`처럼 쓴다. cwd는 workdir 기준 상대 경로나 절대 경로다. 단순 Python, Node, Git 명령은 직접 실행하고 나머지는 Git Bash에서 실행한다. pass는 종료 코드, `literal:문자열`, `regex:정규식`, `/정규식/`, `출력 없음`을 지원한다. 필드는 따옴표 바깥의 가운데점이나 세로줄로 나눈다. 빈 출력에도 정규식과 문자열 조건을 적용한다. Bash를 거쳐 실행한 명령의 126·127은 미확인이다. 직접 실행한 명령에서는 같은 코드에도 pass 조건을 적용한다. 자연어 설명만 있는 명령으로는 결과를 입증할 수 없다. 미확인은 unverified, 자체 판정과 다르면 mismatch다. `file:`은 검토 좌석이 있으면(`pending: critic`) 개봉 결과를 검토 보고서에서 확인하고, 없으면(`pending: executor`) Executor만 연 것이므로 판정에 `self-checked`로 적는다. `user-observed:`는 판정까지 기다린다.
- act와 `review: skip`인 release의 재실행 결과는 `run_log/checks-NN/checks.json`과 행별 로그다. `review: none`과 `loop` 주문에는 재실행 결과가 없다. 좌석이 있는 주문은 `review.json`에 주문·인계 번호와 head, 새 Opus 한 좌석의 종말 검토 원문이 있다. release는 X와 G가 독립 검토를 마쳐야 하며 두 보고서도 그대로 포함한다. 병합과 교차 평가는 없다. 별도 feedback은 X 한 좌석의 `feedback.json`으로 끝난다. `overall.txt`는 스크립트 실행 결과다. 앱은 종말 검토와 완료 행 재실행 결과만 보고 판정한다. 지적을 반영할 때는 앱이 원문 그대로 수정 명령에 넣고 Executor가 수정 범위와 방법을 정한다.
- `seats/`는 임의 이름의 독립 Git 폴더다. `_key/run.jsonl`은 좌석별 실행 기록이다. `measured, not observed`는 명단의 측정값과 현재 파일 크기를 기록했으며 실제 세션에서 읽은 파일은 미확인이라는 뜻이다. 주문과 판정에 블라인드 매핑을 만들거나 붙이지 않는다.

## 시험

격리 회귀 시험은 ops에서 다음 명령으로 실행한다. CLI와 버전 조회를 가짜로 대체한다. 생성한 시험 미디어만 직접 삭제하고, 삭제 거부는 모의한다. 실행별 증빙은 지정한 경로 아래에 남는다.

```powershell
python -B tests/test_ops.py ../ops-test
```

아래는 별도 시험이다. 각 실행은 전용 증빙 폴더를 만든다. 자동 시험은 실제 모델을 호출하지 않는다. `tests/fixture.py smoke`를 직접 실행하면 실제 좌석을 호출하므로 자체 시험에는 쓰지 않는다.

```powershell
python -B tests/fixture.py dummy ../ops-test/minute 60
python -B tests/live_stop.py budget ../ops-test/live_budget
python -B tests/live_stop.py external ../ops-test/live_external
python -B tests/live_samewd.py ../ops-test/live_samewd
```

마지막 세 줄의 정상 종료 코드는 0이다. 중지 시험은 위 Python 명령을 별도 백그라운드 프로세스로 실행하고, 중간 프로세스가 먼저 끝난 다음 남은 루트와 손자의 PID·생성 시각을 대조한다. 예산 시험은 60초 제한과 10초 이내의 보류 작성을 검사한다. 외부 중지 시험은 위 중지와 재개 절의 두 PowerShell 코드 블록에서 주문 경로만 시험 폴더로 바꿔 실행한다. 작업 폴더 시험은 2초 차단, 생성 시각 불일치 거부와 강제 종료 뒤 재시작을 검사한다.

첫 줄은 준비한 가짜 주문에서 60초 자고 보류 파일을 쓰므로 정상 시험 종료 코드는 3이다. 3·6·9시간은 각각 10800, 21600, 32400초를 쓴다. 중지 시험에는 출력된 launch Windows PID를 확인한다. 같은 작업 폴더 시험은 첫 가짜 주문의 `work` 절대 경로를 두 번째 dummy의 초 다음 인자로 넘긴다.

직접 만든 시험 명령서에서 실행기만 바꾸려면 JSON 인자 배열을 환경 변수에 준다. 실제 명령서에는 설정하지 않는다. 가짜 실행기는 표준 입력으로 원래 프롬프트를 받는다. `OPS_SEAT_CLI`는 좌석 CLI 인자 앞에 붙는 시험용 배열이다. 둘 다 한 명령에만 설정한다.

```bash
OPS_EXECUTOR='["python","-B","C:/경로/ops/tests/fake.py","exec","handin","0"]' \
OPS_SEAT_CLI='["python","-B","C:/경로/ops/tests/fake.py","seat"]' \
python -B bin/launch orders/B-YYMMDD-NN
```
