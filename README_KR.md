# GPT 한도 모니터 | Windows 설치 안내

버전 2026.12.26.1 · Windows 10/11 x64 · [원본 프로젝트](https://github.com/cyansky99/gpt-limit-monitor) · [이 포크](https://github.com/skynot0625/gpt-limit-monitor)

먼저 노트북에서 Windows용 Codex 앱에 로그인합니다. 모니터는 이 기기의 Codex 앱에 한도만 요청합니다. 다른 PC의 인증 파일은 필요 없습니다.

## 개인 OneDrive에서 설치

동기화가 끝난 뒤 Windows PowerShell에서 실행합니다. ZIP과 체크섬, 설치 스크립트가 같은 폴더에 있어야 합니다.

~~~powershell
Set-Location (Join-Path $env:OneDriveConsumer 'Tools\GPT-Limit-Monitor')
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\install.ps1
~~~

설치 스크립트가 ZIP의 SHA256을 검사하고 임시 폴더에 풀어 설치합니다. 압축을 이미 풀었다면 그 안의 install.ps1을 실행해도 됩니다. ZIP에는 Python과 Tk를 포함한 서명되지 않은 Windows x64 실행 파일이 있습니다. 관리자 권한, Git, 개발 환경이나 별도 API 키가 필요 없습니다.

## GitHub에서 설치

Git이 있는 PC에서는 아래 명령으로 설치합니다. Codex에 포함된 Python이나 Tk가 있는 64비트 Python 3.10 이상을 자동으로 찾습니다. 찾지 못하면 위 ZIP을 사용하세요.

~~~powershell
git clone https://github.com/skynot0625/gpt-limit-monitor.git
Set-Location gpt-limit-monitor
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\install.ps1
~~~

## 설치 확인과 업데이트

- 설치 위치는 현재 사용자의 %LOCALAPPDATA%\Programs\GPT-Limit-Monitor 입니다. 설치 직후 실행되고 다음 로그인부터 시작프로그램의 GPT Limit Monitor (i5N) 바로 가기로 실행됩니다.
- 이미 모니터가 열려 있으면 먼저 우클릭 메뉴에서 끝내기를 누르세요. 다른 복사본이 이미 실행 중이면 중복 실행되지 않습니다. 업데이트할 때도 종료 후 설치 명령을 다시 실행합니다. 기존 설정을 유지합니다.
- 설치 전 검사만 하려면 설치 명령 끝에 -CheckOnly를 추가합니다. 실행하지 않고 설치하려면 -NoLaunch를 사용합니다.
- ZIP 파일의 SHA256은 Get-FileHash .\GPT-Limit-Monitor-i5N.zip -Algorithm SHA256 결과를 ZIP 옆의 .sha256 파일과 비교하세요. 압축을 푼 파일별 값은 SHA256SUMS.txt에 있습니다.

## 사용법

| 조작 | 기능 |
|---|---|
| 클릭 | 접기와 펼치기 |
| 드래그 | 창 이동 |
| 더블클릭 | 화면 오른쪽 아래로 복귀 |
| 우클릭 | 현재 사용률과 잔여율, 주간 초기화 시각, 주간 소진 목표, 새로 읽기, 표시 설정, 종료 |
| 우클릭 → 티보 리셋 예고 | X 자동 확인, 원문 열기, 목표 여유 시간 변경, 예고 시각 직접 입력 또는 숨기기 |

처음에는 주간 한도만 표시합니다. 펼친 창의 숫자는 잔여율이고, 아래에 사용률과 초기화 시각이 표시됩니다. 막대는 남은 양, 세로선은 정기 초기화까지 남은 시간의 비율입니다. 시각은 노트북의 현지 시간입니다. 5시간 항목도 보려면 주간만 표시를 해제하세요.

주간 목표는 정기 초기화 6시간 전입니다. 더 이른 티보 예고가 확인되면 티보 목표로 표시합니다. 여유 시간은 1·3·6·12시간 중에 고릅니다. 목표 옆의 숫자는 남은 시간과 분입니다. 주간 사용을 아직 시작하지 않았거나 잔량이 없으면 정기 목표를 표시하지 않습니다. 실제 한도를 변경하거나 자동으로 소모하지 않습니다.

## X 확인 범위와 개인정보

기본 3분 간격으로 한도를 읽으며 시작할 때와 매번 새로 읽을 때 X도 확인합니다. 한도 간격을 길게 해도 X는 15분 간격으로 확인합니다. [비공식 공개 기록](https://github.com/PengZoneLab/thsottiaux-Tibo-x-monitor)에서 최근 게시물 주소를 찾고 X oEmbed에서 @thsottiaux의 작성자 정보와 원문을 확인합니다. 명시적인 시간대나 상대 시간이 있는 일부 영어 예고만 자동 반영합니다. 기록 지연, 누락, API 장애, 적용 대상 차이가 있을 수 있습니다. 물음표가 붙은 목표는 재확인 전의 값입니다. 직접 입력이 우선하며 예고가 만료되거나 실행 중 잔량이 회복되면 주간 기준으로 돌아갑니다.

공개 기록과 X에는 Codex 사용량이나 로그인 정보를 보내지 않습니다. 로컬 settings.json에는 화면 설정, 목표 여유 시간, 공개 예고의 ID와 시각 등이 저장됩니다. 사용량 이력은 저장하지 않습니다. 전용 환경 변수 GPT_LIMIT_MONITOR_X_BEARER_TOKEN을 별도로 설정한 경우만 과금될 수 있는 X 최근 검색 API를 사용합니다. 기본 설치에는 키가 필요 없습니다.

## 삭제

모니터를 우클릭해 끝내기를 누른 뒤 다음 명령을 실행하세요. 이 설치본과 설정, 전용 자동 실행 바로 가기만 삭제합니다. Codex 로그인과 OneDrive 배포본은 그대로 남습니다.

~~~powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$env:LOCALAPPDATA\Programs\GPT-Limit-Monitor\uninstall.ps1"
~~~
