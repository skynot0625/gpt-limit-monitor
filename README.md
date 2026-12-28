# GPT Limit Monitor for Windows

[한국어 설치 및 사용 방법](README_KR.md) · [Original project by cyansky99](https://github.com/cyansky99/gpt-limit-monitor) · [MIT](LICENSE)

This fork displays weekly remaining percentages and local reset times from the signed-in Windows Codex desktop app and Antigravity CLI (`agy usage`). The monitor consumes no model tokens. The optional, separate Gemini review helper uses the signed-in Google account and consumes quota only when invoked.

## Install from source

In Windows PowerShell, with Git and a signed-in Codex desktop app:

~~~powershell
git clone https://github.com/skynot0625/gpt-limit-monitor.git
Set-Location gpt-limit-monitor
.\setup-gemini.cmd
~~~

Quit any running monitor before updating. Setup finds the Codex Python runtime or 64-bit Python 3.10+ with Tk, installs Google Antigravity CLI via WinGet if missing, registers a Windows sign-in shortcut, and appends optional review guidance to the user's Codex AGENTS.md once. A new dual installation starts collapsed with a three-hour planning margin. Run `agy login` in a new terminal if needed. For the widget only, use `install.ps1` instead. Uninstalling the widget leaves the Google CLI and the Codex guidance intact.

## Use

Click to collapse or expand, double-click to restore the default position, drag to move and right-click for settings. The filled bar represents quota left and the marker shows time until the scheduled reset. The right-click menu shows exact usage, reset time and the weekly target. Forecasts do not change the bar.

Usage refreshes every three minutes by default. At 06:00 and 18:00 Korea time the widget checks public indexes for posts about Codex and Antigravity resets and verifies authors and content with X oEmbed. Checks may lag or miss posts. An explicit Tibo forecast can move the Codex planning target. Gemini news is shown as unread and never overrides the account reset time. Each source can be disabled in its own submenu. The optional GPT_LIMIT_MONITOR_X_BEARER_TOKEN environment variable opts into the potentially billable X Recent Search API for Tibo. No key is bundled or required.

## Checks

Run python -B -m unittest -v for planner tests. Use install.ps1 -CheckOnly for prerequisites or install.ps1 -Sandbox to test the installation and shortcut in a local .test-install directory. Remove the test with uninstall.ps1 -Sandbox.
