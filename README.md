# GPT Limit Monitor for Windows

[한국어 설치 및 사용 방법](README_KR.md) · [Original project by cyansky99](https://github.com/cyansky99/gpt-limit-monitor) · [MIT](LICENSE)

This fork displays weekly usage, remaining percentage and the local reset time from the signed-in Windows Codex desktop app. It shows a planning target six hours before the weekly reset or an earlier Tibo forecast. No model calls or automatic spending.

## Install from source

In Windows PowerShell, with Git and a signed-in Codex desktop app:

~~~powershell
git clone https://github.com/skynot0625/gpt-limit-monitor.git
Set-Location gpt-limit-monitor
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\install.ps1
~~~

The installer finds the Codex Python runtime or 64-bit Python 3.10+ with Tk. No pip dependencies are needed. The standalone Windows x64 ZIP includes its own runtime. Run the installer beside the ZIP and its checksum, or inside the extracted folder. The installer copies the application to the current user’s LocalAppData and adds a sign-in shortcut. Quit the monitor before an update or removal. Use uninstall.ps1 to remove this installation.

## Use

Click to collapse or expand, double-click to restore the default position, drag to move and right-click for settings. The filled bar represents quota left and the marker shows time until the scheduled reset. The right-click menu shows exact usage, reset time and the weekly target. Forecasts do not change the bar.

By default each refresh checks recent links from a [public archive](https://github.com/PengZoneLab/thsottiaux-Tibo-x-monitor) against X oEmbed. Checks may lag or miss posts. They can be disabled under Tibo reset forecast. Only explicit timing is recognized. A question mark indicates a previous estimate awaiting verification. The optional GPT_LIMIT_MONITOR_X_BEARER_TOKEN environment variable opts into the potentially billable X Recent Search API. No key is bundled or required.

## Checks

Run python -B -m unittest -v for planner tests. Use install.ps1 -CheckOnly for prerequisites or install.ps1 -Sandbox to test the installation and shortcut in a local .test-install directory. Remove the test with uninstall.ps1 -Sandbox.
