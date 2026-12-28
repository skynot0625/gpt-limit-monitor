param([switch]$NoLaunch, [switch]$CheckOnly, [switch]$Sandbox)
$ErrorActionPreference = 'Stop'
$name = 'GPT-Limit-Monitor'
$exe = "$name.exe"
$zip = Join-Path $PSScriptRoot "$name-i5N.zip"
$root = Join-Path $env:LOCALAPPDATA "Programs\$name"
$startup = [Environment]::GetFolderPath('Startup')
if ($Sandbox) {
    $root = Join-Path $PSScriptRoot '.test-install'
    $startup = Join-Path $root 'Startup'
    $NoLaunch = $true
}
function Test-ReleaseHash([string]$Path, [string]$Expected) {
    if ($Expected -notmatch '^[0-9a-fA-F]{64}$' -or (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash -ne $Expected) {
        throw "SHA256 mismatch: $Path"
    }
}
function Find-MonitorPython {
    $candidates = @(
        "$env:USERPROFILE\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\pythonw.exe"
        (Get-Command pythonw.exe -All -ErrorAction SilentlyContinue | Where-Object Source -NotLike '*\Microsoft\WindowsApps\*' | Select-Object -ExpandProperty Source)
        (Get-ChildItem -Path "$env:LOCALAPPDATA\Programs\Python\Python*\pythonw.exe","$env:ProgramFiles\Python*\pythonw.exe" -ErrorAction SilentlyContinue | Select-Object -ExpandProperty FullName)
    )
    foreach ($candidate in $candidates) {
        if (!$candidate -or !(Test-Path -LiteralPath $candidate -PathType Leaf)) { continue }
        $python = Join-Path (Split-Path $candidate) 'python.exe'
        if (!(Test-Path -LiteralPath $python)) { continue }
        & $python -I -B -c 'import sys, tkinter; assert sys.version_info >= (3, 10) and sys.maxsize > 2**32; w=tkinter.Tk(); w.withdraw(); w.destroy()'
        if ($LASTEXITCODE -eq 0) { return $candidate }
    }
    throw 'Python 3.10+ x64 with Tk not found. Use the standalone ZIP instead.'
}

# The same script works beside the ZIP, in the extracted package and in a clone.
$src = $PSScriptRoot
$stage = $null
try {
    if (Test-Path -LiteralPath $zip -PathType Leaf) {
        $sum = (Get-Content -LiteralPath "$zip.sha256" -Raw).Trim().Split(' ')[0]
        Test-ReleaseHash $zip $sum
        $stage = Join-Path ([IO.Path]::GetTempPath()) ("gpt-monitor-" + [guid]::NewGuid().ToString('N'))
        Expand-Archive -LiteralPath $zip -DestinationPath $stage
        $src = $stage
    }
    if (!(Get-AppxPackage -Name OpenAI.Codex)) { throw 'Install Codex for Windows and sign in first.' }
    $files = @('VERSION','LICENSE','README_KR.md','uninstall.ps1','limit-monitor.pyw','reset_planner.py','antigravity_monitor.py','gemini_review.py')
    $standalone = Test-Path -LiteralPath (Join-Path $src $exe) -PathType Leaf
    if ($standalone) {
        $files += @($exe, 'THIRD_PARTY.txt')
        $hashes = @{}
        foreach ($line in (Get-Content -LiteralPath (Join-Path $src 'SHA256SUMS.txt'))) {
            if ($line -match '^([0-9a-fA-F]{64})  ([A-Za-z0-9_.-]+)$') { $hashes[$Matches[2]] = $Matches[1] }
        }
        foreach ($file in $files) { Test-ReleaseHash (Join-Path $src $file) $hashes[$file] }
        $check = Start-Process -FilePath (Join-Path $src $exe) -ArgumentList '--check' -PassThru -Wait -WindowStyle Hidden
        if ($check.ExitCode -ne 0) { throw 'Executable self-test failed.' }
        $target = Join-Path $root $exe
        $arguments = ''
    } else {
        $target = Find-MonitorPython
        $arguments = '-B "' + (Join-Path $root 'limit-monitor.pyw') + '"'
    }
    $version = (Get-Content -LiteralPath (Join-Path $src 'VERSION') -Raw).Trim()
    if ($CheckOnly) { Write-Output "Checks passed: $version"; return }
    if (Test-Path -LiteralPath $root) {
        if (((Get-Item -LiteralPath $root).Attributes -band [IO.FileAttributes]::ReparsePoint) -or
                !(Test-Path -LiteralPath (Join-Path $root '.monitor-install'))) { throw "Unmanaged directory: $root" }
    }
    $link = Join-Path $startup 'GPT Limit Monitor (i5N).lnk'
    $shell = New-Object -ComObject WScript.Shell
    if (Test-Path -LiteralPath $link) {
        $old = $shell.CreateShortcut($link)
        if ($old.WorkingDirectory -ne $root) { throw 'Unrelated startup shortcut exists.' }
    }
    $running = Get-CimInstance Win32_Process -Filter "Name='GPT-Limit-Monitor.exe' OR Name='pythonw.exe'" |
        Where-Object { $_.ExecutablePath -eq (Join-Path $root $exe) -or ($_.CommandLine -and $_.CommandLine.Contains((Join-Path $root 'limit-monitor.pyw'))) }
    if ($running) { throw 'Quit the installed monitor before updating.' }
    New-Item -Path $root -ItemType Directory -Force | Out-Null
    if ($Sandbox) { New-Item -Path $startup -ItemType Directory -Force | Out-Null }
    Set-Content -LiteralPath (Join-Path $root '.monitor-install') -Value 'gpt-limit-monitor/i5N' -Encoding Ascii
    foreach ($file in $files) {
        Copy-Item -LiteralPath (Join-Path $src $file) -Destination (Join-Path $root $file) -Force
    }
    $shortcut = $shell.CreateShortcut($link)
    $shortcut.TargetPath = $target
    $shortcut.Arguments = $arguments
    $shortcut.WorkingDirectory = $root
    $shortcut.Save()
    if (!$NoLaunch) { Start-Process -FilePath $link }
    Write-Output "Installed $version in $root"
    Write-Output "Startup: $link"
} finally {
    if ($stage -and (Test-Path -LiteralPath $stage)) {
        $temp = [IO.Path]::GetFullPath([IO.Path]::GetTempPath()).TrimEnd('\')
        $staged = Get-Item -LiteralPath $stage
        if ($staged.Parent.FullName -eq $temp -and $staged.Name -match '^gpt-monitor-[0-9a-f]{32}$' -and
            !($staged.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            Remove-Item -LiteralPath $staged.FullName -Force -Recurse
        }
    }
}
