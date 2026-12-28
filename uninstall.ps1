param([switch]$Sandbox)
$ErrorActionPreference = 'Stop'
$root = Join-Path $env:LOCALAPPDATA 'Programs\GPT-Limit-Monitor'
$startup = [Environment]::GetFolderPath('Startup')
if ($Sandbox) {
    $root = Join-Path $PSScriptRoot '.test-install'
    $startup = Join-Path $root 'Startup'
}
if (!(Test-Path -LiteralPath $root)) { Write-Output 'Not installed.'; return }
$marker = Join-Path $root '.monitor-install'
if (((Get-Item -LiteralPath $root).Attributes -band [IO.FileAttributes]::ReparsePoint) -or
    !(Test-Path -LiteralPath $marker) -or (Get-Content -LiteralPath $marker -Raw).Trim() -ne 'gpt-limit-monitor/i5N') {
    throw "Unmanaged directory: $root"
}
$exe = Join-Path $root 'GPT-Limit-Monitor.exe'
$scriptPath = Join-Path $root 'limit-monitor.pyw'
$running = Get-CimInstance Win32_Process -Filter "Name='GPT-Limit-Monitor.exe' OR Name='pythonw.exe'" |
    Where-Object { $_.ExecutablePath -eq $exe -or ($_.CommandLine -and $_.CommandLine.Contains($scriptPath)) }
if ($running) { throw 'Right-click the monitor, choose Quit, then run uninstall.ps1 again.' }
$link = Join-Path $startup 'GPT Limit Monitor (i5N).lnk'
if (Test-Path -LiteralPath $link) {
    $old = (New-Object -ComObject WScript.Shell).CreateShortcut($link)
    if ($old.WorkingDirectory -eq $root -and ($old.TargetPath -eq $exe -or $old.Arguments.Contains($scriptPath))) {
        Remove-Item -LiteralPath $link -Force
    }
}
foreach ($file in @('GPT-Limit-Monitor.exe','limit-monitor.pyw','reset_planner.py','settings.json','settings.json.tmp',
                    'antigravity_monitor.py','gemini_review.py','VERSION','LICENSE','README_KR.md','THIRD_PARTY.txt','uninstall.ps1','.monitor-install')) {
    $path = Join-Path $root $file
    if (Test-Path -LiteralPath $path -PathType Leaf) { Remove-Item -LiteralPath $path -Force }
}
if ($Sandbox -and !(Get-ChildItem -LiteralPath $startup -Force)) { [IO.Directory]::Delete($startup) }
if (!(Get-ChildItem -LiteralPath $root -Force)) { [IO.Directory]::Delete($root) }
Write-Output 'Monitor removed. Codex and unrelated files were left untouched.'
