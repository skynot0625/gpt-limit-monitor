# GPT 한도 모니터 | Windows 설치 안내

버전 2026.12.28.2 · Windows 10/11 x64 · [원본 프로젝트](https://github.com/cyansky99/gpt-limit-monitor) · [기반 포크](https://github.com/skynot0625/gpt-limit-monitor)

## 새 PC에서 한 번에 설치

Windows용 Codex에 로그인하고, 기존 모니터가 실행 중이면 우클릭 → 끝내기로 닫습니다. Git과 WinGet을 사용할 수 있는 PowerShell에서 아래 명령을 실행합니다.

~~~powershell
git clone https://github.com/skynot0625/gpt-limit-monitor.git
Set-Location gpt-limit-monitor
.\setup-gemini.cmd
~~~

이미 복제한 폴더가 있으면 그 폴더에서 로컬 변경을 보존한 뒤 `git pull --ff-only`와 `.\setup-gemini.cmd`를 차례로 실행합니다. Git이 없으면 이 저장소의 소스 ZIP을 풀고 setup-gemini.cmd를 더블클릭할 수 있습니다.

설치 프로그램은 필요한 경우 WinGet으로 Google Antigravity CLI를 설치합니다. 기존 모니터 설정을 보존하며, 새로 설치할 때는 접힌 보기와 초기화 3시간 전 목표로 시작합니다. 기존 Codex 공통 지침을 백업하고 선택적 Gemini 검토 방법만 한 번 추가합니다. 다른 PC의 설정이나 인증을 복사하지 않습니다. 새 터미널에서 `agy usage`로 확인하고, 필요한 경우 `agy login`으로 직접 인증하세요. 모니터만 제거해도 CLI와 공통 지침은 남습니다.

## Codex와 Gemini

접은 창과 펼친 창의 Codex, Gemini 두 줄은 각각 해당 계정에서 읽은 주간 잔량입니다. Gemini는 Antigravity CLI의 `agy usage`가 제공하는 Gemini Models 기준입니다. Gemini 웹이나 API 사용량은 포함하지 않습니다. 실패한 경우 대시로 표시하고, 앱을 우클릭한 뒤 Antigravity · Gemini 메뉴에서 상태를 확인할 수 있습니다. 두 목표는 공통으로 설정한 여유 시간을 적용합니다.

앱은 한국 시간 오전 6시와 오후 6시에 [리셋 전용 기록](https://yidinghuiziyou.com/en/ai/antigravity-reset/)과 [공개 뉴스 색인](https://aimodeldb.com/news)에서 @antigravity와 @_mohansolo의 링크를 찾고, X 공개 원문에서 작성자와 리셋 관련 표현을 확인합니다. 최근 14일 이내에 새로 확인한 관련 글은 게시일 없이 ‘Gemini 리셋 소식 · 새 글’로 표시합니다. 우클릭 → Antigravity · Gemini에서 원문 보기, 읽음 표시, 수동 확인이 가능합니다. 색인의 지연이나 누락, 미지원 표현이 있을 수 있습니다. 관련 글에는 과거 리셋이나 정책 안내도 포함될 수 있어 계정 초기화 시각은 CLI 값만 사용합니다.

Gemini 검토는 모니터와 별개로 요청할 때만 실행합니다. 이 폴더의 gemini_review.py에 spec, prompt, review 중 하나를 인자로 주고 별도로 승인한 UTF-8 일반 텍스트만 표준 입력으로 전달합니다. 텍스트는 agy 명령 인자로 전달되어 로컬 프로세스 정보에 보일 수 있으며 Google 계정의 모델 사용량을 소모합니다. 비공개 연구 자료, 계정 정보, 인증 키는 입력하지 마세요. CLI는 별도 빈 폴더에서 실행하며 파일·명령·URL·MCP 접근을 거부하는 세션 설정을 사용합니다. 결과는 제안으로 취급하고 Codex가 검증합니다.

## 복원 또는 다른 Windows PC에 설치

Windows용 Codex에 로그인한 뒤 Google Antigravity CLI가 없으면 `winget install --exact --id Google.AntigravityCLI --source winget --scope user`로 설치합니다. 새 터미널에서 `agy login --status`로 로그인 여부를 확인하고 필요하면 `agy login`으로 직접 인증하세요. `agy usage`에서 Gemini Models 주간 잔량을 확인합니다. 계정 인증 파일을 복사하지 마세요.

이 버전의 소스 ZIP을 새 폴더에 풀고, 그 폴더에서 PowerShell을 열어 다음 명령을 실행합니다. 설치 스크립트는 Codex에 포함된 Python이나 Tk가 있는 64비트 Python 3.10 이상을 찾습니다.

~~~powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\install.ps1
~~~

## 설치 확인과 업데이트

- 설치 위치는 현재 사용자의 %LOCALAPPDATA%\Programs\GPT-Limit-Monitor 입니다. 설치 직후 실행되고 다음 로그인부터 시작프로그램의 GPT Limit Monitor (i5N) 바로 가기로 실행됩니다.
- 이미 모니터가 열려 있으면 먼저 우클릭 메뉴에서 끝내기를 누르세요. 다른 복사본이 이미 실행 중이면 중복 실행되지 않습니다. 업데이트할 때도 종료 후 설치 명령을 다시 실행합니다. 기존 설정을 유지합니다.
- 설치 전 검사만 하려면 설치 명령 끝에 -CheckOnly를 추가합니다. 실행하지 않고 설치하려면 -NoLaunch를 사용합니다.
- Gemini에 승인한 공개 문장을 검토시킬 때 사용하는 예시는 아래와 같습니다. PowerShell 7 기준입니다.

~~~powershell
$python = "$env:USERPROFILE\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
$review = "$env:LOCALAPPDATA\Programs\GPT-Limit-Monitor\gemini_review.py"
'사과 두 개에 두 개를 더하면 다섯 개라는 주장을 검토해 주세요.' | & $python -B $review review
~~~

## 사용법

| 조작 | 기능 |
|---|---|
| 클릭 | 접기와 펼치기 |
| 드래그 | 창 이동 |
| 더블클릭 | 화면 오른쪽 아래로 복귀 |
| 우클릭 | 현재 사용률과 잔여율, 주간 초기화 시각, 주간 소진 목표, 새로 읽기, 표시 설정, 종료 |
| 우클릭 → 티보 리셋 예고 | X 자동 확인, 원문 열기, 목표 여유 시간 변경, 예고 시각 직접 입력 또는 숨기기 |

처음에는 주간 한도만 표시합니다. 펼친 창의 숫자는 잔여율이고, 아래에 사용률과 초기화 시각이 표시됩니다. 막대는 남은 양, 세로선은 정기 초기화까지 남은 시간의 비율입니다. 시각은 노트북의 현지 시간입니다. 5시간 항목도 보려면 주간만 표시를 해제하세요.

주간 목표는 정기 초기화 6시간 전입니다. 더 이른 티보 예고가 확인되면 ‘티보 리셋’에 공지의 예고 시각을, ‘소진 목표’에 그보다 여유 시간만큼 앞선 시각을 표시합니다. 여유 시간은 1·3·6·12시간 중에 고릅니다. 각 줄 오른쪽의 숫자는 해당 시각까지 남은 시간과 분입니다. 주간 사용을 아직 시작하지 않았거나 잔량이 없으면 정기 목표를 표시하지 않습니다. 실제 한도를 변경하거나 자동으로 소모하지 않습니다.

## X 확인 범위와 개인정보

한도는 기본 3분 간격으로 읽습니다. 앱이 한국 시간 매일 오전 6시와 오후 6시에 X를 별도로 확인합니다. 첫 실행이나 자동 확인을 켤 때 즉시 한 번 확인합니다. 마지막 성공 시각을 저장하고, 절전이나 앱 종료로 놓친 확인은 다음 실행 때 한 번 보충합니다. 조회에 실패하면 15분 뒤 또는 다음 정시 중 이른 때에 재시도합니다. 우클릭 → 티보 리셋 예고 → 지금 X 원문 확인으로 직접 조회할 수도 있습니다.

[비공식 공개 기록](https://github.com/PengZoneLab/thsottiaux-Tibo-x-monitor)에서 최근 게시물 주소를 찾고 X oEmbed에서 @thsottiaux의 작성자 정보와 원문을 확인합니다. 명시적인 시간대나 상대 시간이 있는 일부 영어 예고만 자동 반영합니다. 기록 지연, 누락, API 장애, 적용 대상 차이가 있을 수 있습니다. 물음표가 붙은 목표는 재확인 전의 값입니다. 직접 입력이 우선하며 예고가 만료되거나 실행 중 잔량이 회복되면 주간 기준으로 돌아갑니다.

공개 기록과 X에는 Codex 사용량이나 로그인 정보를 보내지 않습니다. 로컬 settings.json에는 화면 설정, 목표 여유 시간, 공개 예고의 ID와 시각 등이 저장됩니다. 사용량 이력은 저장하지 않습니다. 전용 환경 변수 GPT_LIMIT_MONITOR_X_BEARER_TOKEN을 별도로 설정한 경우만 과금될 수 있는 X 최근 검색 API를 사용합니다. 기본 설치에는 키가 필요 없습니다.

## 삭제

모니터를 우클릭해 끝내기를 누른 뒤 다음 명령을 실행하세요. 이 설치본과 설정, 전용 자동 실행 바로 가기만 삭제합니다. Codex 로그인과 OneDrive 배포본은 그대로 남습니다.

~~~powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$env:LOCALAPPDATA\Programs\GPT-Limit-Monitor\uninstall.ps1"
~~~
