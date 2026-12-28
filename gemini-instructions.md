<!-- BEGIN OPTIONAL GEMINI REVIEW -->
## Codex와 Gemini 선택적 협업

사용자가 Gemini(제미나이) 또는 Antigravity와 함께 검토해 달라고 요청하면 Codex가 구현과 검증을 맡고 Gemini에는 텍스트 검토만 요청한다. 단순 작업이나 한도 확인에는 모델을 호출하지 않는다. Gemini 의견은 제안으로 취급하고 Codex가 독립적으로 검증한 결과와 구분한다.

전송이 승인된 비민감 텍스트만 사용한다. 인증 정보와 키, 비공개 자료, 전체 대화나 저장소를 임의로 보내지 않는다. 입력은 로컬 agy 명령 인자로 전달될 수 있다. PowerShell 7에서 $approvedText는 UTF-8로 12000바이트 이내, $role은 명세 작성 spec, 프롬프트 개선 prompt, 독립 검토 review 중 하나로 지정한다.

~~~powershell
$python = '__PYTHON__'
$review = Join-Path $env:LOCALAPPDATA 'Programs\GPT-Limit-Monitor\gemini_review.py'
$approvedText | & $python -B $review $role
if ($LASTEXITCODE -ne 0) { throw 'Gemini 검토 실패' }
~~~

기존 Google 로그인을 사용한다. 별도 과금 API나 자동 승인으로 우회하지 않는다. 검토 실패 시 사용자에게 알리고 독립 작업을 계속한다. 실제 파일 수정, 원격 작업, 실험과 기록은 기존 지침 및 승인 범위에 따라 Codex가 담당한다.
<!-- END OPTIONAL GEMINI REVIEW -->
