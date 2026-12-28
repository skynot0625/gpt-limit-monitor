param([switch]$Sandbox)
$ErrorActionPreference = 'Stop'
$programs = Join-Path $env:LOCALAPPDATA 'Programs'
$root = Join-Path $programs 'GPT-Limit-Monitor'
$codex = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $env:USERPROFILE '.codex' }
if ($Sandbox) {
    $root = Join-Path $PSScriptRoot '.test-install'
    $codex = Join-Path $root 'test-codex'
}
function Find-AgCli {
    $paths = @(
        "$env:LOCALAPPDATA\agy\bin\agy.exe"
        "$env:LOCALAPPDATA\Microsoft\WinGet\Links\agy.exe"
        (Get-ChildItem "$env:LOCALAPPDATA\Microsoft\WinGet\Packages\Google.AntigravityCLI_*\agy.exe" -ErrorAction SilentlyContinue | Select-Object -ExpandProperty FullName)
    )
    foreach ($path in $paths) {
        if ($path -and (Test-Path -LiteralPath $path -PathType Leaf)) { return $path }
    }
}
$installer = Join-Path $PSScriptRoot 'install.ps1'
& $installer -CheckOnly -Sandbox:$Sandbox
if (!$Sandbox) {
    $cli = Find-AgCli
    if (!$cli) {
        & winget.exe install --exact --id Google.AntigravityCLI --source winget --scope user
        $cli = Find-AgCli
        if (!$cli) { throw 'Install Antigravity CLI from https://antigravity.google and retry.' }
    }
}
& $installer -NoLaunch -Sandbox:$Sandbox
$settings = Join-Path $root 'settings.json'
if (!(Test-Path -LiteralPath $settings)) {
    [IO.File]::WriteAllText($settings, '{"margin":3,"folded":true}', [Text.UTF8Encoding]::new($false))
}
$shortcut = if ($Sandbox) { Join-Path $root 'Startup' } else { [Environment]::GetFolderPath('Startup') }
$link = Join-Path $shortcut 'GPT Limit Monitor (i5N).lnk'
$pythonw = (New-Object -ComObject WScript.Shell).CreateShortcut($link).TargetPath
$python = Join-Path (Split-Path -Parent $pythonw) 'python.exe'
if (!(Test-Path -LiteralPath $python)) { throw 'Use the source package with Python and Tk.' }
New-Item -ItemType Directory -Path $codex -Force | Out-Null
$instructions = Join-Path $codex 'AGENTS.md'
$exists = Test-Path -LiteralPath $instructions
$utf8 = [Text.UTF8Encoding]::new($false, $true)
$previous = if ($exists) { [IO.File]::ReadAllText($instructions, $utf8) } else { '' }
if (!$previous.Contains('<!-- BEGIN OPTIONAL GEMINI REVIEW -->')) {
    $section = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'gemini-instructions.md'), $utf8)
    $section = $section.Replace('__PYTHON__', $python.Replace("'","''"))
    if ($exists) {
        $backup = "$instructions.before-gemini-" + (Get-Date -Format 'yyyyMMdd-HHmmss-fff') + '.bak'
        Copy-Item -LiteralPath $instructions -Destination $backup
    }
    [IO.File]::AppendAllText($instructions, "`r`n`r`n" + $section.Trim() + "`r`n", $utf8)
    Write-Output 'Added the opt-in Gemini review instructions to Codex.'
} else { Write-Output 'Existing Gemini review instructions preserved.' }
if (!$Sandbox) {
    Start-Process -FilePath $link -WindowStyle Hidden
    $usage = & $cli usage 2>$null
    if ($LASTEXITCODE -eq 0 -and ($usage -match 'Gemini.*Weekly')) {
        Write-Output 'Gemini weekly usage available. Monitor started.'
    } else {
        Write-Output 'Check agy login --status in a new terminal and run agy login if needed. No account was copied.'
    }
}
