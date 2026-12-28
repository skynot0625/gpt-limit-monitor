"""GPT 한도 모니터: 5시간 한도와 주간 한도를 보여 주는 작은 플로팅 창.

값은 윈도우 Codex 앱에 들어 있는 codex.exe의 app-server에 물어서 읽는다(모델을 부르지 않는다).
"""
import ctypes
import json
import os
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
import webbrowser
from tkinter import simpledialog, messagebox
from ctypes import wintypes
from functools import lru_cache
from time import perf_counter

import reset_planner as planner
import antigravity_monitor as ag

HERE = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))
SETTINGS = os.path.join(HERE, "settings.json")
TITLE = "GPT 한도 모니터"
DEFAULTS = {"interval_min": 3, "theme": "auto", "lang": "auto", "topmost": True, "folded": False,
            "ag_follow": True, "ag_checked": 0, "ag_post": "", "ag_seen": "",
            "weekly_only": True, "follow": True, "margin": 6, "notice": None, "ignored": "", "x_checked": 0,
            "week_only": False,   # 5시간 한도가 없는 계정(Pro 등)인가. 읽을 때마다 알아서 바뀌고, 다음에 켤 때 처음부터 한 줄로 뜨게 적어 둔다
            "pos": None}   # pos: [모니터 영역 넷, 가까운 모서리, 그 모서리에서 떨어진 거리 둘(배율 100% 기준)]
INTERVALS = (1, 3, 5, 10, 30)
RETRY_SEC = 60        # 읽기에 실패했을 때 다시 읽기까지. 실패가 이어지면 두 배씩 늘려
RETRY_MAX = 300       # 여기까지
GRACE_SEC = 90        # 읽을 때가 이만큼 지나도 새 값이 없으면 옛 값으로 본다
RESET_GRACE = 15      # 초기화가 이만큼 지났는데 새 값이 없으면 옛 값으로 본다
HANG_SEC = 70         # 읽기가 이만큼 끝나지 않으면 실패로 친다
ANIM_MS = 150         # 접고 펼 때 움직이는 시간. 0이면 움직이지 않고 바로 바뀐다. 윈도우의 애니메이션 설정은 따르지 않는다

# ── 치수(px, 배율 100% 기준) ──
G = dict(w=280, h=172, pad_x=16, pad_top=12, head=22, base=18, head_bar=6, bar=14, bar_r=4, bar_cap=8, cap=14,
         sep=18, badge=18, badge_pad=6, tick=2, tick_over=4, tick_halo=1,
         fs_name=14, fs_num=20, fs_pct=12, fs_cap=12, fs_badge=12,
         f_w=238, f_h=58, f_pad_x=12, f_pad_y=10, f_row=16, f_gap=6, f_lab=58, f_bar=112, f_num=44,
         f_bar_h=10, f_bar_r=3, f_tick_over=3, f_badge_pad=4, fs_f_name=12, fs_f_num=13, fs_f_badge=11)
COLOR = {
    "lt": dict(win="#ffffff", edge="#d3d9d6", tx="#17201c", sub="#46514b", trk="#e3e7e5", neu="#838f8a",
               red="#d63b37", redtx="#c8352f", blue="#1f6feb", bluetx="#1b62d8", off="#c3cac6", offtx="#56625c",
               crs="#fbe3e1", crst="#ab2b28"),
    "dk": dict(win="#1e2422", edge="#39423f", tx="#eef2f0", sub="#b9c3be", trk="#39423f", neu="#7c8783",
               red="#f0625d", redtx="#ff8078", blue="#4f97ff", bluetx="#7db2ff", off="#4b5551", offtx="#a0aaa5",
               crs="#4a2826", crst="#ffb8b2")}

# ── 신호 규칙 ──  t = 남은 시간 %, u = 남은 양 %
SHORT_RATIO, SHORT_GAP, SHORT_LOW = .6, 15, 10
WASTE_TIME, WASTE_GAP = 30, 25
LIMITS = (("5h", 300), ("week", 10080))              # 이름(문구 표에서 찾는다), 길이(분)

# ── 문구 ──  줄마다 LANGS의 순서대로. 언어를 더하려면 LANGS와 줄마다 하나씩 더한다
LANGS = (("ko", "한국어"), ("en", "English"))            # 메뉴에는 그 언어로 쓴 이름이 나온다
TEXT = {
    # 창. 접은 창에서 이름은 이름 칸(36px)에, 크레딧 표시는 숫자 칸(44px)에 들어가야 한다. {} 자리의 글은 굵게 나온다
    "5h": ("5시간", "5h"), "week": ("주간", "7d"),
    "d": ("{}일", "{}d"), "h": ("{}시간", "{}h"), "m": ("{}분", "{}m"),
    "date": ("%m-%d %H:%M", "%b %#d, %H:%M"),
    "reset": ("{} 뒤 초기화", "Resets in {}"),
    "idle": ("쓰기 시작하면 {}", "Resets {} after first use"),
    "old": ("{}에 읽은 값", "As of {}"),
    "reading": ("읽는 중", "Loading…"), "failed": ("읽지 못함", "Couldn't load"), "none": ("정보 없음", "No data"),
    "credit": ("크레딧", "Credit"), "credit_more": (" 사용 중", "s in use"),   # 접은 창의 글, 펼친 창에서 거기에 이어지는 글
    # 메뉴
    "read_at": ("{}에 읽음", "Updated {}"), "never": ("아직 읽지 못함", "No data yet"),
    "error": ("읽기 실패: {}", "Couldn't load: {}"),
    "refresh": ("지금 새로 읽기", "Refresh now"), "unfold": ("펼치기", "Expand"), "fold": ("접기", "Collapse"),
    "every": ("새로 읽는 간격", "Refresh every"), "min": ("{}분", "{} min"),
    "theme": ("창 색", "Theme"), "auto": ("윈도우 설정 따름", "Use Windows setting"), "lt": ("밝게", "Light"), "dk": ("어둡게", "Dark"),
    "lang": ("언어 (Language)", "Language"),
    "topmost": ("항상 위에 두기", "Always on top"), "quit": ("끝내기", "Quit"),
    "weekly_only": ("주간만 표시", "Weekly only"),
    "tibo": ("티보 리셋 예고", "Tibo reset forecast"),
    "follow": ("매일 오전 6시 · 오후 6시 X 확인 (한국 시간)", "Check X daily at 06:00 and 18:00 KST"),
    "check_now": ("지금 X 원문 확인", "Check X now"),
    "unavailable": ("X 확인 실패 · 기존 목표는 이전 값", "X unavailable · previous target retained"),
    "checked": ("X 원문 확인 {}", "Checked X {}"),
    "checking": ("X 확인 중…", "Checking X…"),
    "source": ("X에서 원문 보기", "Open post on X"),
    "profile": ("X에서 티보 보기", "Open Tibo on X"),
    "manual": ("예고 시각 직접 입력…", "Enter forecast time…"),
    "prompt": ("예고 시각 (현지 시간)  YYYY-MM-DD HH:MM", "Forecast (local time)  YYYY-MM-DD HH:MM"),
    "invalid": ("앞으로 7일 이내의 시각을 입력하세요.", "Enter a time in the next 7 days."),
    "clear": ("이번 예고 숨기기", "Dismiss this forecast"),
    "margin": ("소진 목표 여유 시간", "Planning buffer"),
    "forecast": ("예고 시각 {} · 미확정", "Forecast {} · unconfirmed"),
    "tibo_reset": ("티보 리셋", "Tibo reset"),
    "goal": ("소진 목표", "Target"), "past": ("목표 지남", "Past goal"),
    "custom": ("직접 설정", "Manual"),
    "weekly_goal": ("Codex 목표", "Codex goal"),
    "ag_goal": ("Gemini 목표", "Gemini goal"),
    "ag_post": ("Gemini 리셋 소식", "Gemini reset news"),
    "ag_new": ("새 글", "New"),
    "ag_seen": ("확인한 글로 표시", "Mark as read"),
    "ag_error": ("Gemini 한도 조회 실패 · agy 로그인 확인", "Gemini unavailable · check agy login"),
    "ag_network": ("X 확인 실패 · 재시도 예정", "X unavailable · retry scheduled"),
    "ag_empty": ("최근 확인한 리셋 관련 글 없음", "No recent reset posts found"),
    "usage": ("주간 사용 {:.1f}% · 잔여 {:.1f}%", "Used {:.1f}% · Left {:.1f}%"),
    "weekly_reset": ("주간 초기화 {}", "Weekly reset {}"),
    "weekly_plan": ("주간 소진 목표 {}", "Weekly target {}"),
    "week_cap": ("사용 {:.0f}% · {} 초기화", "Used {:.0f}% · Resets {}"),
    # 실패 이유
    "err_app": ("Codex 앱을 찾지 못함", "Codex app not found"),
    "err_codex": ("Codex가 답하지 않음", "No response from Codex"),
    "err_empty": ("한도 정보가 비어 있음", "No limit data"),
    "err_windows": ("윈도우가 답하지 않음", "No response from Windows"),
    "err_hang": ("읽기가 끝나지 않음", "Timed out"),
}


def tr(lang, key):
    return TEXT[key][[k for k, _ in LANGS].index(lang)]


def is_short(t, u):
    return u < t and ((u < t * SHORT_RATIO and t - u >= SHORT_GAP) or u <= SHORT_LOW)


def is_waste(t, u):
    return t <= WASTE_TIME and u - t >= WASTE_GAP


def states(a, b, c, d):
    """5시간의 (남은 시간, 남은 양), 주간의 (남은 시간, 남은 양) → 두 한도의 상태. 시간이 None이면 시작 전."""
    def one(t, u):
        if u <= 0:
            return "zero"
        if t is None:
            return "idle"
        return "short" if is_short(t, u) else "waste" if is_waste(t, u) else "ok"
    x, y = one(a, b), one(c, d)
    if y == "zero":
        x = "off"                                   # 주간을 다 쓰면 5시간이 남아도 쓸 수 없다
    elif x == "waste" and c is not None and d < c:
        x = "ok"                                    # 주간이 모자라면 5시간을 다 쓰라고 하지 않는다
    return x, y


def duration(sec, lang="ko"):
    """큰 단위 둘까지: 4일 17시간, 2시간 45분, 45분"""
    m = max(1, int(sec / 60 + .5))
    d, h, q = m // 1440, m % 1440 // 60, m % 60
    parts = ((d, "d"), (h, "h")) if d else ((h, "h"), (q, "m"))
    return " ".join(tr(lang, k).format(n) for n, k in parts if n)


def clock(ts, lang="ko"):
    fmt = "%H:%M" if time.localtime(ts)[:3] == time.localtime()[:3] else tr(lang, "date")
    return time.strftime(fmt, time.localtime(ts))


# ── 값 읽기 ──
class ReadError(Exception):
    pass


_exe = None


def hidden():
    """프로그램을 부를 때 창도, 마우스 커서의 "작업 중" 표시도 나오지 않게 한다."""
    return dict(creationflags=subprocess.CREATE_NO_WINDOW, startupinfo=subprocess.STARTUPINFO(dwFlags=0x80))


def find_codex():
    """설치 폴더 이름에 버전이 들어 있어 앱이 업데이트되면 바뀐다. 그래서 매번 윈도우에 물어본다."""
    cmd = ("[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
           "Get-AppxPackage -Name OpenAI.Codex | Sort-Object {[version]$_.Version} -Descending |"
           " Select-Object -First 1 -ExpandProperty InstallLocation")
    out = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", cmd],
                         stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                         timeout=30, **hidden()).stdout
    path = os.path.join(out.decode("utf-8", "replace").strip(), "app", "resources", "codex.exe")
    if not os.path.isfile(path):
        raise ReadError("err_app")
    return path


def read_limits():
    """{300: (남은 양 %, 초기화 시각, 시작 전인가), 10080: (...)}. 없는 한도는 빠지고, 읽지 못한 한도는 None"""
    global _exe
    if not _exe or not os.path.isfile(_exe):
        _exe = find_codex()
    try:
        return parse_limits(ask(_exe), time.time())
    except (OSError, ReadError):
        _exe = None                                  # 다음에는 위치부터 다시 찾는다
        raise


def ask(exe, timeout=25):
    p = subprocess.Popen([exe, "app-server"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL, encoding="utf-8", errors="replace",
                         cwd=os.path.expanduser("~"), **hidden())
    timer = threading.Timer(timeout, p.kill)
    timer.start()

    def send(o):
        p.stdin.write(json.dumps(o) + "\n")
        p.stdin.flush()

    def wait(i):
        for line in p.stdout:
            try:
                m = json.loads(line)
            except ValueError:
                continue
            if isinstance(m, dict) and m.get("id") == i and "method" not in m:
                if "error" in m:
                    raise ReadError(str((m["error"] or {}).get("message"))[:80])
                return m.get("result") or {}
        raise ReadError("err_codex")

    try:
        send({"id": 1, "method": "initialize", "params": {"clientInfo": {"name": "usage-monitor", "version": "1.0"}}})
        wait(1)
        send({"method": "initialized"})
        send({"id": 2, "method": "account/rateLimits/read", "params": {"excludeResetCreditDetails": True}})
        return wait(2)
    finally:
        timer.cancel()
        try:
            p.stdin.close()
        except OSError:
            pass
        try:
            p.wait(2)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
        p.stdout.close()


def parse_limits(result, now):
    limits, out = result.get("rateLimits") or {}, {}
    for w in (limits.get("primary"), limits.get("secondary")):
        if not w:                                    # 그 한도가 없는 계정
            continue
        mins = None
        try:
            mins = int(w["windowDurationMins"])
            left, reset = 100 - float(w["usedPercent"]), float(w["resetsAt"])
        except (TypeError, KeyError, ValueError):
            out[mins] = None                         # 있기는 한데 읽지 못했다. 없는 것과 구별한다
            continue
        left = min(100., max(0., left))
        # 하나도 안 썼고 초기화 시각이 "지금부터 꼭 한 창 뒤"면 아직 시계가 돌지 않는 것이다
        out[mins] = (left, reset, left >= 100 and reset - now >= mins * 60 - 90)
    if not any(out.values()):
        raise ReadError("err_empty")
    return out


# ── 화면에 보일 내용 ──
def item(name, st, num, t, u, cap):
    """cap: (글, 굵은가) 순서대로 이어 붙일 조각들. num이 None이면 숫자 대신 크레딧 표시."""
    return dict(name=name, st=st, num=num, t=t, u=u, cap=cap)


def make_view(data, read_at, now, stale, failed=False, lang="ko"):
    """읽은 값을 지금 시각 기준으로 풀어 두 줄의 내용으로 만든다."""
    def cap(key, bold=""):
        a, _, b = tr(lang, key).partition("{}")
        return [(s, k) for s, k in ((a, False), (bold, True), (b, False)) if s]
    if data is None:
        return [item(tr(lang, n), "stale", "–", None, 0, cap("failed" if failed else "reading")) for n, _ in LIMITS]
    vals = []
    for _, mins in LIMITS:
        if not data.get(mins):
            vals.append(None)
            continue
        left, reset, idle = data[mins]
        rest = max(0., reset - now)
        vals.append((None if idle else min(100., rest / (mins * 60) * 100), left, rest))
    known = [v if v else (None, 100, 0) for v in vals]
    st = states(known[0][0], known[0][1], known[1][0], known[1][1])
    out = []
    for (name, mins), v, s in zip(LIMITS, vals, st):
        name = tr(lang, name)
        if v is None:
            out.append(item(name, "stale", "–", None, 0, cap("none")))
            continue
        t, u, rest = v
        num = str(0 if u <= 0 else max(1, int(u + .5)))
        if stale:
            out.append(item(name, "stale", num, t, u, cap("old", clock(read_at, lang))))
        elif t is None:
            out.append(item(name, s, num, t, u, cap("idle", duration(mins * 60, lang))))
        elif mins == 10080:
            stamp = time.strftime("%m/%d %H:%M", time.localtime(data[mins][1]))
            out.append(item(name, s, None if s == "zero" else num, t, u,
                            [(tr(lang, "week_cap").format(100 - u, stamp), False)]))
        else:
            out.append(item(name, s, None if s == "zero" else num, t, u, cap("reset", duration(rest, lang))))
    return out


# ── 윈도우 ──
NOWHERE = "+-32000+-32000"                           # 화면 밖
user32, dwmapi, kernel32 = ctypes.windll.user32, ctypes.windll.dwmapi, ctypes.WinDLL("kernel32", use_last_error=True)
user32.GetAncestor.restype = user32.FindWindowW.restype = user32.GetForegroundWindow.restype = wintypes.HWND
user32.SetForegroundWindow.argtypes = user32.DestroyWindow.argtypes = [wintypes.HWND]
user32.CreatePopupMenu.restype = wintypes.HMENU
user32.DestroyMenu.argtypes = [wintypes.HMENU]
user32.AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR]
user32.TrackPopupMenuEx.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int, wintypes.HWND, ctypes.c_void_p]
user32.CreateWindowExW.restype = wintypes.HWND
user32.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD] + [ctypes.c_int] * 4 \
    + [wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, ctypes.c_void_p]
HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, ctypes.c_size_t, ctypes.c_ssize_t)
user32.SetWindowsHookExW.restype = ctypes.c_void_p
user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, ctypes.c_void_p, wintypes.DWORD]
user32.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]
user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
user32.GetWindowLongPtrW.restype = user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND] + [ctypes.c_int] * 4 + [wintypes.UINT]
user32.GetDpiForWindow.argtypes = [wintypes.HWND]
user32.MonitorFromRect.restype = wintypes.HANDLE
user32.MonitorFromRect.argtypes = [ctypes.POINTER(wintypes.RECT), wintypes.DWORD]
user32.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
dwmapi.DwmSetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
kernel32.CreateMutexW.restype = wintypes.HANDLE
kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD)]


def monitor_of(x, y, w, h):
    """그 자리에서 가장 가까운 모니터의 (전체 영역, 작업 표시줄을 뺀 영역)"""
    r = wintypes.RECT(int(x), int(y), int(x + w), int(y + h))
    info = MONITORINFO(cbSize=ctypes.sizeof(MONITORINFO))
    if not user32.GetMonitorInfoW(user32.MonitorFromRect(ctypes.byref(r), 2), ctypes.byref(info)):
        return None                                  # 모니터가 바뀌는 중
    f = lambda q: (q.left, q.top, q.right, q.bottom)
    return f(info.rcMonitor), f(info.rcWork)


def windows_is_dark():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
    except OSError:
        return False


def windows_lang():
    """윈도우의 표시 언어가 한국어면 한국어, 아니면 영어"""
    return "ko" if kernel32.GetUserDefaultUILanguage() & 0x3ff == 0x12 else "en"


def native_menu(items, x, y, dark):
    """윈도우 기본 메뉴를 띄우고 고른 항목의 값을 돌려준다(고르지 않으면 None).
    items: None은 구분선, (글, 값, 표시)는 항목. 값이 목록이면 하위 메뉴, None이면 고를 수 없는 줄이다.
    닫힐 때까지 멈춰 있으므로 화면을 그리는 스레드가 아닌 곳에서 부른다."""
    try:                                             # 메뉴를 밝게(3) 또는 어둡게(2). 문서에 없는 기능이라 없으면 넘어간다
        ux = ctypes.WinDLL("uxtheme")
        ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_int)((135, ux))(2 if dark else 3)
        ctypes.WINFUNCTYPE(None)((136, ux))()
    except (OSError, AttributeError):
        pass
    values = []

    def build(rows):
        m = user32.CreatePopupMenu()
        for row in rows:
            if row is None:
                user32.AppendMenuW(m, 0x800, 0, None)
                continue
            label, value, checked = row
            label = label.replace("&", "&&")
            if isinstance(value, list):
                user32.AppendMenuW(m, 0x10, build(value), label)
            else:
                values.append(value)
                user32.AppendMenuW(m, (1 if value is None else 0) | (8 if checked else 0), len(values), label)
        return m

    menu, front = build(items), user32.GetForegroundWindow()
    owner = user32.CreateWindowExW(0x80, "STATIC", None, 0x80000000, x, y, 0, 0, None, None, None, None)
    user32.SetForegroundWindow(owner)                # 이렇게 해야 바깥을 눌렀을 때 메뉴가 닫힌다
    n = user32.TrackPopupMenuEx(menu, 0x102, x, y, owner, None)
    if front and user32.GetForegroundWindow() == owner:
        user32.SetForegroundWindow(front)            # 입력을 원래 쓰던 창으로 돌려준다
    user32.DestroyWindow(owner)
    user32.DestroyMenu(menu)
    return values[n - 1] if n else None


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


@lru_cache(4096)
def mix(color, bg, a):
    """color를 a만큼, bg를 나머지만큼 섞은 색"""
    return "#%02x%02x%02x" % tuple(round(p * a + q * (1 - a)) for p, q in zip(rgb(color), rgb(bg)))


@lru_cache(64)
def corner(r):
    """반지름 r인 모서리의 픽셀마다 네모 안쪽에 든 넓이의 비율. [모서리 끝에서 센 줄][칸]"""
    n = 4
    d = [[i + (k + .5) / n for k in range(n)] for i in range(r)]
    return [[sum(p * p + q * q <= r * r for p in d[i] for q in d[j]) / (n * n) for i in range(r)] for j in range(r)]


def round_rect(w, h, r, fill, bg, split=0, left=None):
    """모서리를 부드럽게 다듬은 네모 그림. 왼쪽 split 픽셀은 left 색으로 칠한다."""
    img = tk.PhotoImage(width=w, height=h)
    img.put(fill, to=(0, 0, w, h))
    if left and split > 0:
        img.put(left, to=(0, 0, min(split, w), h))
    r = min(r, w // 2, h // 2)
    if r:
        of = lambda x: left if left and x < split else fill
        for xs in (range(r), range(w - r, w)):       # 왼쪽 모서리 둘, 오른쪽 모서리 둘
            far = [min(x, w - 1 - x) for x in xs]
            rows = ["{" + " ".join(mix(of(x), bg, a[r - 1 - k]) for x, k in zip(xs, far)) + "}" for a in reversed(corner(r))]
            img.put(" ".join(rows), to=(xs[0], 0))
            img.put(" ".join(reversed(rows)), to=(xs[0], h - r))
    return img


def load_settings(path):
    s = dict(DEFAULTS)
    try:
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, ValueError):
        return s
    if not isinstance(raw, dict):
        return s
    ok = {"interval_min": lambda v: type(v) is int and 1 <= v <= 240, "theme": lambda v: v in ("auto", "lt", "dk"),
          "weekly_only": lambda v: type(v) is bool, "follow": lambda v: type(v) is bool,
          "margin": lambda v: type(v) is int and v in planner.MARGINS, "notice": planner.valid_notice,
          "x_checked": lambda v: type(v) is int and 0 <= v <= time.time(),
          "ag_checked": lambda v: type(v) is int and 0 <= v <= time.time(),
          "ag_follow": lambda v: type(v) is bool, "ag_post": ag.valid_post, "ag_seen": ag.valid_post,
          "ignored": lambda v: isinstance(v, str) and len(v) == 19 and v.isascii() and v.isdigit(),
          "lang": lambda v: v in ["auto"] + [k for k, _ in LANGS],
          "topmost": lambda v: type(v) is bool, "folded": lambda v: type(v) is bool, "week_only": lambda v: type(v) is bool,
          "pos": lambda v: isinstance(v, list) and len(v) == 7 and v[4] in ("nw", "ne", "sw", "se")
          and all(type(n) in (int, float) and abs(n) < 1e6 for n in v[:4] + v[5:])}
    s.update({k: raw[k] for k, f in ok.items() if k in raw and f(raw[k])})
    return s


class App:
    def __init__(self, reader=read_limits, settings_path=SETTINGS, scale=None):
        self.reader, self.path, self.fixed_scale = reader, settings_path, scale
        self.set = load_settings(settings_path)
        self.data = self.read_at = self.error = None
        self.reading, self.next_read, self.q = False, 0, queue.Queue()
        self.checking, self.checked = False, self.set["x_checked"]
        self.next_check = planner.next_check(self.checked)
        self.archive_error, self.notices = False, queue.Queue()
        self.ag_quota = self.ag_at = None
        self.ag_busy, self.ag_failed, self.ag_due = False, False, 0
        self.ag_scanning, self.ag_net_error = False, False
        self.ag_next = planner.next_check(self.set["ag_checked"])
        self.ag_queue = queue.Queue()
        self.job = self.fails = 0
        self.clock_back = False
        self.shown = self.drag = self.go = None      # go: 접고 펴는 움직임 [처음 정도, 끝 정도, 시작한 때, 걸리는 시간]
        self.stepping = False
        self.last = self.netting = None              # last: 방금 한 클릭 (누른 때, x, y). 더블클릭인지 가릴 때 쓴다
        self.menu_open, self.picked = False, queue.Queue()

        # Tk는 첫 창을 만들 때 스스로 활성화해 쓰던 창의 입력을 빼앗는다. 다 뜰 때까지만 활성화를 막는다
        no = HOOKPROC(lambda code, w, l: 1 if code == 5 else 0)
        hook = user32.SetWindowsHookExW(5, no, None, kernel32.GetCurrentThreadId())
        self.root = root = tk.Tk()
        root.withdraw()
        root.title(TITLE)
        root.overrideredirect(True)
        root.report_callback_exception = lambda *e: None if sys.stderr is None else sys.__excepthook__(*e)
        self.cv = tk.Canvas(root, highlightthickness=0, bd=0)
        self.cv.place(x=0, y=0)                      # 창보다 커도 되게 둔다(움직이는 동안은 펼친 크기로 둔다)
        for ev, f in (("<ButtonPress-1>", self.press), ("<B1-Motion>", self.move), ("<ButtonRelease-1>", self.release),
                      ("<Button-3>", self.menu)):
            self.cv.bind(ev, f)
        root.update_idletasks()
        self.hwnd = user32.GetAncestor(root.winfo_id(), 2)
        self.rescale()
        self.place_first()
        self.draw()
        root.attributes("-topmost", self.set["topmost"])
        root.deiconify()
        root.update_idletasks()
        self.style()
        # 첫 클릭에 창이 접히면 두 번째 클릭이 창 밖에 떨어져 뒤의 다른 창을 누른다. 그 자리를 잠깐 덮어 대신 받는 보이지 않는 창
        self.net = net = tk.Toplevel(root)
        net.overrideredirect(True)
        net.attributes("-alpha", .005, "-topmost", True)
        net.geometry("1x1" + NOWHERE)
        net.bind("<ButtonPress-1>", self.press_net)
        net.update_idletasks()
        h = user32.GetAncestor(net.winfo_id(), 2)
        user32.SetWindowLongPtrW(h, -20, (user32.GetWindowLongPtrW(h, -20) | 0x08000080) & ~0x40000)
        user32.UnhookWindowsHookEx(hook)
        self.tick()

    # ── 창 ──
    def style(self):
        """작업 표시줄과 Alt+Tab에 나오지 않고, 클릭해도 쓰던 창의 입력을 빼앗지 않게 한다. 모서리는 윈도우가 둥글게."""
        ex = user32.GetWindowLongPtrW(self.hwnd, -20)
        user32.SetWindowLongPtrW(self.hwnd, -20, (ex | 0x08000080) & ~0x40000)
        v = ctypes.c_int(2)
        dwmapi.DwmSetWindowAttribute(self.hwnd, 33, ctypes.byref(v), 4)
        self.edge()

    def edge(self):
        r, g, b = rgb(COLOR[self.theme()]["edge"])
        v = ctypes.c_int(r | g << 8 | b << 16)
        dwmapi.DwmSetWindowAttribute(self.hwnd, 34, ctypes.byref(v), 4)

    def theme(self):
        t = self.set["theme"]
        return t if t != "auto" else "dk" if windows_is_dark() else "lt"

    def lang(self):
        v = self.set["lang"]
        return v if v != "auto" else windows_lang()

    def t(self, key):
        return tr(self.lang(), key)

    @property
    def weekly(self):
        override = self.set["weekly_only"]
        return self.set["week_only"] if override is None else override

    def rescale(self):
        """모니터 배율과 언어, 줄 수에 맞춰 치수와 글꼴을 다시 만든다. 바뀐 것이 없으면 False."""
        s, lang, one = made = self.fixed_scale or (user32.GetDpiForWindow(self.hwnd) or 96) / 96, self.lang(), self.weekly
        if made == getattr(self, "made", None):
            return False
        self.s, self.made = s, made
        self.m = m = {k: max(1, round(v * s)) for k, v in G.items()}
        if one:                                      # 한 줄만큼 낮춘다
            m["h"] -= m["head"] + m["head_bar"] + m["bar"] + m["bar_cap"] + m["cap"] + m["sep"]
            m["f_h"] -= m["f_row"] + m["f_gap"]
        m["h"] += m["head"] + m["head_bar"] + m["bar"] + m["bar_cap"] + m["cap"] + m["sep"]
        m["f_h"] += m["f_row"] + m["f_gap"]
        self.base_heights = m["h"], m["f_h"]
        self.layout(time.time())
        fam = set(tkfont.families(self.root))
        if {"Pretendard", "Pretendard Medium", "Pretendard SemiBold"} <= fam:
            # 배율이 낮으면 글자의 획이 1픽셀로 가늘어져서 보조 글자도 굵은 것을 쓴다
            kinds = {400: ("Pretendard SemiBold" if s < 1.5 else "Pretendard Medium", "normal"), 600: ("Pretendard SemiBold", "normal"), 700: ("Pretendard", "bold")}
        elif lang == "ko":
            f = "맑은 고딕" if "맑은 고딕" in fam else "Malgun Gothic"   # 영어 윈도우에서는 영어 이름으로 나온다
            kinds = {400: (f, "normal"), 600: (f, "bold"), 700: (f, "bold")}
        else:
            kinds = {400: ("Segoe UI Semibold" if s < 1.5 else "Segoe UI", "normal"), 600: ("Segoe UI Semibold", "normal"), 700: ("Segoe UI", "bold")}
        self.kinds, self.fonts = kinds, {}
        return True

    def font(self, size, weight):
        k = (size, weight)
        if k not in self.fonts:
            fam, w = self.kinds[weight]
            self.fonts[k] = tkfont.Font(self.root, family=fam, weight=w, size=-self.m.get(size, size))
        return self.fonts[k]

    def layout(self, now):
        week = (self.data or {}).get(10080)
        self.goal, self.goal_kind = planner.plan(self.set["notice"], self.set["margin"], now, week)
        rows = len(self.timer_rows(now))
        extra = rows * round(22 * self.s)
        self.m["h"], self.m["f_h"] = (height + extra for height in self.base_heights)

    def size(self):
        return (self.m["f_w"], self.m["f_h"]) if self.set["folded"] else (self.m["w"], self.m["h"])

    def place(self, x, y):
        """창이 모니터 밖으로 나가지 않게 맞춘 뒤 옮긴다."""
        w, h = self.size()
        mon = monitor_of(x, y, w, h)
        if mon:
            l, t, r, b = mon[0]
            x, y = max(l, min(r - w, round(x))), max(t, min(b - h, round(y)))
        self.x, self.y = x, y
        self.root.geometry(f"{w}x{h}+{x}+{y}")

    def place_first(self):
        if self.set["pos"]:
            self.settle()
        else:
            self.go_corner()

    def go_corner(self):
        """처음 뜨는 자리(주 모니터의 오른쪽 아래)로 간다."""
        w, h = self.size()
        _, (l, t, r, b) = monitor_of(0, 0, 1, 1) or (0, (0, 0, 1280, 720))
        self.place(r - w - round(16 * self.s), b - h - round(16 * self.s))
        self.keep()

    def keep(self, change=lambda: None):
        """지금 자리를 "어느 모니터의 어느 모서리에서 얼마나"로 기억한다. change는 그 사이에 할 일(배율 바꾸기)."""
        w, h = self.size()
        mon = monitor_of(self.x, self.y, w, h)
        change()
        if mon:
            l, t, r, b = mon[0]
            s, e = self.y + h / 2 > (t + b) / 2, self.x + w / 2 > (l + r) / 2
            gx, gy = r - w - self.x if e else self.x - l, b - h - self.y if s else self.y - t
            self.set["pos"] = [l, t, r, b, "ns"[s] + "we"[e], round(gx / self.s, 2), round(gy / self.s, 2)]

    def spot(self, w, h):
        """크기가 w, h인 창이 기억한 모서리에 붙어 있을 자리. 모니터가 바뀌는 중이면 None"""
        l, t, r, b, a, gx, gy = self.set["pos"]
        mon = monitor_of(l, t, r - l, b - t)
        if not mon:
            return
        l, t, r, b = mon[0]
        gx, gy = round(gx * self.s), round(gy * self.s)
        x, y = r - w - gx if "e" in a else l + gx, b - h - gy if "s" in a else t + gy
        return max(l, min(r - w, x)), max(t, min(b - h, y))

    def settle(self):
        """기억한 자리로 간다. 접거나 펴도, 배율이나 해상도가 바뀌어도 같은 모서리에 붙어 있고,
        모니터가 빠지면 남은 모니터의 같은 모서리로 갔다가 돌아오면 제자리로 간다."""
        w, h = self.size()
        q = self.spot(w, h)
        if not q:
            return
        if self.go:                                  # 움직이는 동안에는 끝날 자리만 알아 둔다. 창은 frame이 옮긴다
            self.x, self.y = q
        elif (*q, w, h) != getattr(self, "at", None) or q != (self.x, self.y):
            self.place(*q)
            self.at = (*q, w, h)

    def toggle(self):
        v = self.value()
        self.set["folded"] = f = not self.set["folded"]
        self.save()                                  # 움직임이 끝나기를 기다리지 않고 끝난 상태를 적는다
        if ANIM_MS and self.spot(1, 1):
            if v is None:
                v = int(f)
                self.cv.configure(width=self.m["w"], height=self.m["h"])
                self.root.update_idletasks()
            # 도중에 다시 누르면 그 자리에서 돌아간다. 남은 거리만큼만 시간을 쓴다
            self.go = [v, 1 - f, perf_counter(), max(.001, ANIM_MS / 1000 * abs(1 - f - v))]
            self.settle()
            if not self.stepping:
                self.step()
        else:
            self.go = None
            self.settle()
            self.draw()

    # ── 접고 펴는 움직임 ──  접은 창의 막대가 그대로 길어지고 두꺼워져 펼친 창의 막대가 된다
    def value(self):
        """펼친 정도(0 접힘 ~ 1 펼침). 움직이는 중이 아니면 None. 끝에서 부드럽게 멈춘다.
        그린 것은 다음 화면 주사에 보이므로 그만큼(60Hz의 한 주사) 앞선 때의 모습을 그린다."""
        if not self.go:
            return None
        a, b, t0, dur = self.go
        return a + (b - a) * (1 - (1 - min(1., (perf_counter() - t0 + .016) / dur)) ** 3)

    def step(self):
        """한 장면. 시간으로 정도를 정하므로 느린 PC에서는 장면을 건너뛰고 제때 끝난다."""
        self.stepping = False
        if self.go and perf_counter() - self.go[2] < self.go[3]:
            self.stepping = True
            self.root.after(0, self.step)            # 장면 사이의 간격은 frame의 DwmFlush가 화면 주사에 맞춘다
            self.draw()
        else:
            self.finish()

    def finish(self):
        """움직임을 그만두고 끝난 모습으로 간다."""
        if self.go:
            self.go = None
            self.draw()
            self.frame(*self.size(), wait=False)     # 앞 장면에 바로 이어서, 기다리지 않고 끝낸다
            self.settle()

    def frame(self, w, h, wait=True):
        """창 틀을 방금 준비한 그림과 같은 화면 주사 안에 바꾼다. 어긋나면 붙어 있는 모서리가 떨린다.
        화면이 막 나간 직후까지 기다렸다가, 틀을 바꾸고 곧바로 그린다."""
        q = self.spot(w, h)
        if q:
            if wait:
                dwmapi.DwmFlush()
            user32.SetWindowPos(self.hwnd, None, *q, w, h, 0x14)
        self.root.update_idletasks()

    def save(self):
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.set, f, ensure_ascii=False, indent=1)
            os.replace(tmp, self.path)
        except OSError:
            pass                                     # 저장을 못 해도 창은 계속 쓴다

    # ── 마우스 ──  끌면 옮기고, 끌지 않고 떼면 접거나 편다. 더블클릭하면 처음 뜨는 자리로 간다
    def press(self, e):
        last, self.last, now = self.last, None, perf_counter()
        self.uncast()
        if self.menu_open:                           # 메뉴를 닫으려고 누른 것
            return
        if last and now - last[0] <= user32.GetDoubleClickTime() / 1000 \
                and max(abs(e.x_root - last[1]), abs(e.y_root - last[2])) <= 5 * self.s:
            return self.home()
        self.drag = [e.x_root, e.y_root, self.x, self.y, False, now]

    def press_net(self, e):
        self.press(e)
        self.drag = None                             # 더블클릭이 아니면 아무 일도 하지 않는다

    def cast(self, x, y):
        """창이 접혀서 x, y가 창 밖이 되면 더블클릭을 기다리는 동안 그 자리를 덮는다."""
        w, h = self.size()
        if self.x <= x < self.x + w and self.y <= y < self.y + h:
            return
        r = round(5 * self.s)
        self.net.geometry(f"{2 * r + 1}x{2 * r + 1}+{x - r}+{y - r}")
        self.net.lift()
        self.netting = self.root.after(user32.GetDoubleClickTime(), self.uncast)

    def uncast(self):
        if self.netting:
            self.root.after_cancel(self.netting)
            self.netting = None
            self.net.geometry("1x1" + NOWHERE)

    def home(self):
        """처음 뜨는 자리로 간다. 더블클릭의 첫 클릭이 접거나 편 것은 되돌린다."""
        self.drag = self.go = None
        self.set["folded"] = not self.set["folded"]
        self.draw()
        self.go_corner()
        if self.rescale():                           # 배율이 다른 모니터에서 왔다
            self.draw()
            self.go_corner()
        self.save()

    def move(self, e):
        if not self.drag:
            return
        dx, dy = e.x_root - self.drag[0], e.y_root - self.drag[1]
        if self.drag[4] or abs(dx) + abs(dy) > 5 * self.s:
            self.drag[4] = True
            self.finish()
            self.place(self.drag[2] + dx, self.drag[3] + dy)

    def release(self, e):
        d, self.drag = self.drag, None
        if not d:
            return
        if not d[4]:
            self.last = d[5], e.x_root, e.y_root
            self.toggle()
            return self.cast(e.x_root, e.y_root)
        self.keep(self.rescale)                      # 배율이 다른 모니터로 옮겼을 수 있다
        self.settle()
        self.draw()
        self.save()

    def menu(self, e):
        if self.menu_open:
            return
        self.menu_open, do, s, t = True, lambda f, *a: (f, a), self.set, self.t
        pick = lambda key, v, label: (label, do(self.apply, key, v), s[key] == v)
        items = [(t("read_at").format(clock(self.read_at, self.lang())) if self.read_at else t("never"), None, False)]
        week = (self.data or {}).get(10080)
        if week:
            left, reset, idle = week
            items.append((t("usage").format(100 - left, left), None, False))
            if not idle:
                for key, stamp in (("weekly_reset", reset), ("weekly_plan", reset - s["margin"] * 3600)):
                    items.append((t(key).format(time.strftime("%Y-%m-%d %H:%M", time.localtime(stamp))), None, False))
        if self.error:
            why = t(self.error) if self.error.startswith("err_") else self.error   # Codex가 보낸 글은 그대로 보인다
            items.append((t("error").format(why), None, False))
        notice = s["notice"]
        sub = [(t("follow"), do(self.apply, "follow", not s["follow"]), s["follow"])]
        if s["follow"]:
            sub.append((t("check_now"), do(self.check_archive) if not self.checking else None, False))
            if self.checking:
                sub.append((t("checking"), None, False))
            elif self.archive_error:
                sub.append((t("unavailable"), None, False))
            elif self.checked:
                sub.append((t("checked").format(clock(self.checked, self.lang())), None, False))
        if notice:
            sub.append((t("forecast").format(clock(notice[1], self.lang())), None, False))
        if notice and notice[0]:
            sub.append((t("source"), do(webbrowser.open, planner.PROFILE + "/status/" + notice[0]), False))
        else:
            sub.append((t("profile"), do(webbrowser.open, planner.PROFILE), False))
        sub += [None, (t("margin"), [pick("margin", n, t("h").format(n)) for n in planner.MARGINS], False),
                (t("manual"), do(self.enter_notice), False)]
        if notice:
            sub.append((t("clear"), do(self.dismiss_notice), False))
        google = [(t("follow"), do(self.apply, "ag_follow", not s["ag_follow"]), s["ag_follow"])]
        if self.ag_failed:
            google.append((t("ag_error"), None, False))
        if self.ag_quota:
            pct, stamp = self.ag_quota
            google += [(t("usage").format(100 - pct, pct), None, False),
                       (t("read_at").format(clock(self.ag_at, self.lang())), None, False),
                       (t("weekly_reset").format(time.strftime("%Y-%m-%d %H:%M", time.localtime(stamp))), None, False)]
        if s["ag_follow"]:
            google += [None, (t("check_now"), None if self.ag_scanning else do(self.ag_start, True), False)]
            if self.ag_scanning or self.ag_net_error:
                google.append((t("checking" if self.ag_scanning else "ag_network"), None, False))
            if s["ag_checked"]:
                google.append((t("checked").format(clock(s["ag_checked"], self.lang())), None, False))
            if s["ag_post"]:
                google.append((t("source") + " · @" + s["ag_post"].split("/")[3],
                               do(webbrowser.open, s["ag_post"]), False))
                if s["ag_post"].rsplit("/", 1)[-1] > s["ag_seen"].rsplit("/", 1)[-1]:
                    google.append((t("ag_seen"), do(self.apply, "ag_seen", s["ag_post"]), False))
            elif s["ag_checked"] and not self.ag_net_error:
                google.append((t("ag_empty"), None, False))
        for author in ("_mohansolo", "antigravity"):
            google.append(("@" + author, do(webbrowser.open, "https://x.com/" + author), False))
        items += [(t("refresh"), do(self.refresh_all), False),
                  (t("unfold" if s["folded"] else "fold"), do(self.toggle), False), None,
                  (t("weekly_only"), do(self.apply, "weekly_only", not self.weekly), self.weekly),
                  (t("tibo"), sub, False),
                  ("Antigravity · Gemini", google, False),
                  (t("every"), [pick("interval_min", n, t("min").format(n)) for n in INTERVALS], False),
                  (t("theme"), [pick("theme", v, t(v)) for v in ("auto", "lt", "dk")], False),
                  (t("lang"), [pick("lang", "auto", t("auto"))] + [pick("lang", v, n) for v, n in LANGS], False),
                  (t("topmost"), do(self.apply, "topmost", not s["topmost"]), s["topmost"]), None,
                  (t("quit"), do(self.root.destroy), False)]

        def work(x=e.x_root, y=e.y_root, dark=self.theme() == "dk"):
            got = None
            try:
                got = native_menu(items, x, y, dark)
            finally:
                self.picked.put(got)
        self.root.after(50, self.menu_done)
        threading.Thread(target=work, daemon=True).start()

    def menu_done(self):
        try:
            got = self.picked.get_nowait()
        except queue.Empty:
            self.root.after(50, self.menu_done)
            return
        self.menu_open = False
        if got:
            got[0](*got[1])

    def apply(self, key, value):
        self.set[key] = value
        if key == "ag_follow":
            self.ag_next = self.set["ag_checked"] = 0
            if value:
                self.ag_start(True)
        if key == "interval_min":
            self.ag_due = min(self.ag_due, time.time() + value * 60)
        if key == "follow":
            self.next_check = 0
            self.set["x_checked"] = self.checked = 0
            if not value and self.set["notice"] and self.set["notice"][0]:
                self.set["notice"] = None
            self.check_archive()
        self.root.attributes("-topmost", self.set["topmost"])
        if self.read_at:
            self.next_read = min(self.next_read, self.read_at + self.set["interval_min"] * 60)
        self.save()
        if self.rescale() and not self.drag:
            self.settle()
        self.draw()

    # ── 티보 예고: 한도 읽기와 독립적으로 동작한다 ──
    def enter_notice(self):
        fmt = "%Y-%m-%d %H:%M"
        notice = self.set["notice"]
        initial = time.strftime(fmt, time.localtime(notice[1])) if notice else ""
        value = simpledialog.askstring(self.t("tibo"), self.t("prompt"), initialvalue=initial, parent=self.root)
        if value is None:
            return
        try:
            stamp = int(time.mktime(time.strptime(value.strip(), fmt)))
            if not time.time() < stamp <= time.time() + 7 * 86400:
                raise ValueError
        except (ValueError, OverflowError, OSError):
            messagebox.showerror(self.t("tibo"), self.t("invalid"), parent=self.root)
            return
        if notice and notice[0]:
            self.set["ignored"] = notice[0]
        self.apply("notice", ["", stamp])

    def dismiss_notice(self):
        notice = self.set["notice"]
        if notice and notice[0]:
            self.set["ignored"] = notice[0]
        self.apply("notice", None)

    def check_archive(self):
        if not self.set["follow"] or self.checking:
            return
        self.checking = True
        self.check_started = int(time.time())

        def work(current=self.set["notice"]):
            try:
                self.notices.put((planner.fetch_notice(time.time(), current), False))
            except Exception:
                self.notices.put((None, True))
        threading.Thread(target=work, daemon=True).start()
        self.root.after(200, self.collect_notice)

    def collect_notice(self):
        try:
            notice, self.archive_error = self.notices.get_nowait()
        except queue.Empty:
            self.root.after(200, self.collect_notice)
            return
        self.checking = False
        current = self.set["notice"]
        if not self.set["follow"]:
            return
        now = time.time()
        if self.archive_error:
            self.next_check = min(now + planner.RETRY_SEC, planner.next_check(now))
            self.draw()
            return
        self.set["x_checked"] = self.checked = self.check_started
        self.next_check = planner.next_check(self.checked)
        if (notice and notice[1] > now
                and notice[0] > self.set["ignored"]
                and (not current or (current[0] and notice[0] >= current[0])) and notice != current):
            self.apply("notice", notice)
        elif not notice and current and current[0]:
            self.apply("notice", None)
        else:
            self.save()
            self.draw()

    # ── 읽기 ──
    def start_read(self):
        if self.reading:
            return
        self.reading, self.job, self.began = True, self.job + 1, time.monotonic()

        def work(job=self.job):
            try:
                self.q.put((job, self.reader(), None))
            except subprocess.TimeoutExpired:
                self.q.put((job, None, "err_windows"))
            except Exception as e:                   # 무엇이 잘못되든 창은 살아 있고 실패로 보인다
                self.q.put((job, None, (str(e) or type(e).__name__)[:60]))
        self.root.after(100, self.collect)
        threading.Thread(target=work, daemon=True).start()

    def collect(self):
        try:
            job, data, err = self.q.get_nowait()
        except queue.Empty:
            if time.monotonic() - self.began < HANG_SEC:
                self.root.after(100, self.collect)
                return
            job, data, err = self.job, None, "err_hang"
        if job != self.job:                          # 포기한 읽기가 뒤늦게 보낸 답
            self.root.after(100, self.collect)
            return
        now, self.reading, self.error = time.time(), False, err
        if err is None:
            old, new = (self.data or {}).get(10080), data.get(10080)
            if self.set["notice"] and old and new and new[0] > old[0]:
                self.dismiss_notice()                 # 잔량이 이미 회복됐다
            self.data, self.read_at, self.fails, self.clock_back = data, now, 0, False
            # 그 전에 초기화되는 한도가 있으면 초기화 직후에, 이미 지난 초기화 시각이 왔으면 곧 다시 읽는다
            soon = [v[1] + 3 if v[1] + 3 > now else now + RETRY_SEC for v in data.values() if v and not v[2]]
            self.next_read = min([now + self.set["interval_min"] * 60] + soon)
            self.set_rows(set(data) == {LIMITS[1][1]})
        else:
            self.fails += 1
            self.next_read = now + min(RETRY_MAX, RETRY_SEC * 2 ** min(self.fails - 1, 9))
        self.draw()

    def set_rows(self, week_only):
        """5시간 한도가 없으면 주간 한 줄만 보인다. 창은 붙어 있는 모서리를 지키며 낮아지거나 높아진다."""
        if week_only == self.set["week_only"]:
            return
        self.go = None                               # 접고 펴는 중이었으면 끝난 모습으로 간다
        self.set["week_only"] = week_only
        self.rescale()
        self.draw()
        if self.drag:                                # 끄는 중에는 기억한 자리로 돌아가지 않는다
            self.place(self.x, self.y)
        else:
            self.settle()
        self.save()

    def stale(self, now):
        if self.data is None or self.clock_back:
            return True
        passed = any(v and not v[2] and now > v[1] + RESET_GRACE for v in self.data.values())
        return passed or now > self.read_at + self.set["interval_min"] * 60 + GRACE_SEC

    def refresh_all(self):
        self.start_read()
        self.ag_start(False)

    def ag_start(self, news):
        if news:
            if self.ag_scanning or not self.set["ag_follow"]:
                return
            self.ag_scanning = True
        else:
            if self.ag_busy:
                return
            self.ag_busy = True
        started, old = int(time.time()), self.set["ag_post"]

        def run():
            try:
                data = ag.find_post(started, old) if news else ag.usage()
            except Exception:
                data = None
            self.ag_queue.put((news, started, data))
        threading.Thread(target=run, daemon=True).start()

    def ag_poll(self, now):
        while True:
            try:
                news, started, data = self.ag_queue.get_nowait()
            except queue.Empty:
                break
            if news:
                self.ag_scanning = False
                if not self.set["ag_follow"]:
                    continue
                self.ag_net_error = data is None
                if self.ag_net_error:
                    self.ag_next = min(now + planner.RETRY_SEC, planner.next_check(now))
                else:
                    if (data and not self.set["ag_checked"] and not self.set["ag_seen"]
                            and planner.posted_at(data.rsplit("/", 1)[1]) < started - 86400):
                        self.set["ag_seen"] = data
                    self.set.update(ag_checked=started, ag_post=data)
                    self.ag_next = planner.next_check(started)
                    self.save()
            else:
                self.ag_busy, self.ag_failed = False, data is None
                self.ag_due = now + self.set["interval_min"] * 60
                if data is not None:
                    self.ag_quota, self.ag_at = data, now
                    if data[1] > now:
                        self.ag_due = min(self.ag_due, data[1] + 3)
        if now >= self.ag_due or self.ag_due > now + self.set["interval_min"] * 60:
            self.ag_start(False)
        if self.set["ag_follow"] and (now >= self.ag_next or self.ag_next > now + 43200):
            self.ag_start(True)

    def ag_fresh(self, now):
        return (self.ag_quota and not self.ag_failed and self.ag_quota[1] > now
                and 0 <= now - self.ag_at < self.set["interval_min"] * 60 + GRACE_SEC)

    def ag_item(self, now):
        if not self.ag_fresh(now):
            label = self.t("failed" if self.ag_failed or self.ag_quota else "reading")
            return item("Gemini", "stale", "–", None, 0, [(label, False)])
        pct, reset = self.ag_quota
        remain = min(100., (reset - now) / 6048)
        stamp = time.strftime("%m/%d %H:%M", time.localtime(reset))
        return item("Gemini", "short" if pct < 10 else "gemini", str(round(pct)), remain, pct,
                    [(self.t("week_cap").format(100 - pct, stamp), False)])

    def tick(self):
        self.root.after(5000, self.tick)             # 아래에서 무슨 일이 있어도 다음 차례는 온다
        now = time.time()
        self.ag_poll(now)
        if self.set["notice"] and now >= self.set["notice"][1]:
            self.dismiss_notice()
            self.start_read()
        if self.set["follow"] and (now >= self.next_check or self.next_check > now + 12 * 3600):
            self.check_archive()
        if self.read_at and now < self.read_at - 5 and not self.clock_back:
            self.clock_back, self.next_read = True, 0   # 시계가 뒤로 갔다. 새로 읽을 때까지 옛 값으로 본다
        self.next_read = min(self.next_read, now + max(RETRY_MAX, self.set["interval_min"] * 60))
        if now >= self.next_read:                    # 잠자기에서 깬 경우 포함
            self.start_read()
        if not self.drag:
            if self.fixed_scale is None:
                self.rescale()
            self.settle()
        self.draw()

    # ── 그리기 ──
    def draw(self, view=None):
        now = time.time()
        size = self.size()
        self.layout(now)
        if self.size() != size and not self.drag and self.set["pos"]:
            self.settle()
        view = view or make_view(self.data, self.read_at, now, self.stale(now), bool(self.error), self.lang())
        if self.weekly:
            view = view[-1:]
        view[-1]["name"] = "Codex"
        if len(view) > 1:
            view[0]["name"] = "GPT 5h"
        view.append(self.ag_item(now))
        th, folded, v = self.theme(), self.set["folded"], self.value()
        timers = self.timer_rows(now)
        key = (repr(view), th, folded, self.s, v, timers)
        if key == self.shown:
            return
        if self.shown and self.shown[1] != th:
            self.edge()
        self.shown, self.c = key, COLOR[th]
        self.imgs = []
        w, h = self.size()
        if v is not None:
            # 세로가 먼저, 가로가 나중에 움직인다. 함께 움직이면 막대가 이름과 숫자를 지나간다
            self.v = v, max(0., (v - .3) / .7) ** 2, 1 - (1 - v) ** 2
            w, h = self.m["w"], self.m["h"]
        self.cv.delete("all")
        self.cv.configure(width=w, height=h, bg=self.c["win"])
        self.root.configure(bg=self.c["win"])
        for i, d in enumerate(view):
            (self.row_mid if v is not None else self.row_folded if folded else self.row_full)(i, d)
        m = self.m
        if v is not None:
            _, vx, vy = self.v
            w = round(m["f_w"] + (m["w"] - m["f_w"]) * vx)
            h = round(m["f_h"] + (m["h"] - m["f_h"]) * vy)
        for i, (label, remaining, color) in enumerate(reversed(timers)):
            x = m["f_pad_x"] if folded else m["pad_x"]
            y = h - round(26 * self.s) - i * round(22 * self.s)
            top = self.mid(y, m["f_row"], "fs_cap", 600)
            self.text(x, top, label, "fs_cap", 600, self.c["sub"])
            self.text(w - x, top, remaining, "fs_cap", 600, self.c[color], "ne")
        if v is not None:
            self.frame(w, h)

    def timer_rows(self, now):
        rows = []
        if self.goal is not None:
            if self.goal_kind == "goal":
                rows.append(self.timer_text("tibo_reset", self.set["notice"][1], now))
            rows.append(self.timer_text(self.goal_kind, self.goal, now))
        if self.ag_fresh(now) and self.ag_quota[0] > 0:
            rows.append(self.timer_text("ag_goal", self.ag_quota[1] - self.set["margin"] * 3600, now))
        url = self.set["ag_post"]
        if self.set["ag_follow"] and url and url.rsplit("/", 1)[-1] > self.set["ag_seen"].rsplit("/", 1)[-1]:
            rows.append((self.t("ag_post"), self.t("ag_new"), "bluetx"))
        return tuple(rows)

    def timer_text(self, kind, stamp, now):
        label = self.t(kind)
        if kind in ("goal", "tibo_reset") and (self.archive_error or not self.checked):
            label += "?"
        label += time.strftime(" %m/%d %H:%M", time.localtime(stamp))
        seconds = stamp - now
        if seconds <= 0:
            return label, self.t("past"), "redtx"
        minutes = int(seconds // 60)
        return label, "−%d:%02d" % divmod(minutes, 60), "redtx" if minutes < 60 else "bluetx"

    def text(self, x, top, s, size, weight, color, anchor="nw"):
        self.cv.create_text(x, top, text=s, font=self.font(size, weight), fill=color, anchor=anchor)

    def mid(self, top, height, size, weight):
        """높이 height인 줄의 가운데에 글자를 놓을 때의 윗변"""
        return top + round((height - self.font(size, weight).metrics("linespace")) / 2)

    def picture(self, x, y, *a, **k):
        self.imgs.append(round_rect(*a, **k))
        self.cv.create_image(x, y, image=self.imgs[-1], anchor="nw")

    def colors(self, d):
        """(막대, 숫자, %, 글자, 보조 글자) 색"""
        c, st = self.c, d["st"]
        if st == "off":                              # 쓸 수 없는 것은 양이므로 막대와 숫자만 흐리게 한다
            return c["off"], c["offtx"], c["offtx"], c["tx"], c["sub"]
        if st == "stale":
            return c["off"], c["offtx"], c["offtx"], c["offtx"], c["offtx"]
        if st == "gemini":
            return c["blue"], c["bluetx"], c["bluetx"], c["tx"], c["sub"]
        if st == "short":
            return c["red"], c["redtx"], c["redtx"], c["tx"], c["sub"]
        if st == "waste":
            return c["blue"], c["bluetx"], c["bluetx"], c["tx"], c["sub"]
        return c["neu"], c["tx"], c["sub"], c["tx"], c["sub"]

    def bar(self, d, x, y, w, h, r, over, color, line):
        m, c = self.m, self.c
        px = lambda v: int(w * v / 100 + .5)
        t = None if d["t"] is None else px(d["t"])
        u = max(m["tick"], px(d["u"])) if d["u"] > 0 else 0
        if t and u and abs(u - t) <= w * .025:       # 색의 끝이 선과 거의 겹치면 선에 맞춘다
            u = t
        self.picture(x, y, w, h, r, c["trk"], c["win"], u, color)
        if t is not None:
            k, a = m["tick"], m["tick_halo"]
            q = x + max(0, min(w - k, t - k // 2))
            box = lambda x0, y0, x1, y1, f: self.cv.create_rectangle(x0, y0, x1, y1, fill=f, width=0)
            box(max(x, q - a), y, min(x + w, q + k + a), y + h, c["win"])
            box(q, y - over, q + k, y + h + over, line)

    def badge(self, right, top, h, s, size, pad, r):
        w = self.font(size, 600).measure(s) + 2 * pad
        self.picture(right - w, top, w, h, r, self.c["crs"], self.c["win"])
        self.text(right - w + pad, self.mid(top, h, size, 600), s, size, 600, self.c["crst"])

    def row_full(self, i, d):
        m = self.m
        fill, num, pct, tx, sub = self.colors(d)
        x, w = m["pad_x"], m["w"] - 2 * m["pad_x"]
        y = m["pad_top"] + i * (m["head"] + m["head_bar"] + m["bar"] + m["bar_cap"] + m["cap"] + m["sep"])
        top = lambda size, weight: y + m["base"] - self.font(size, weight).metrics("ascent")
        self.text(x, top("fs_name", 600), d["name"], "fs_name", 600, tx)
        if d["num"] is None:
            self.badge(x + w, y + (m["head"] - m["badge"]) // 2, m["badge"], self.t("credit") + self.t("credit_more"),
                       "fs_badge", m["badge_pad"], m["bar_r"])
        elif d["num"] == "–":
            self.text(x + w, top("fs_num", 700), "–", "fs_num", 700, num, "ne")
        else:
            pw = self.font("fs_pct", 600).measure("%")
            self.text(x + w, top("fs_pct", 600), "%", "fs_pct", 600, pct, "ne")
            self.text(x + w - pw - m["tick_halo"], top("fs_num", 700), d["num"], "fs_num", 700, num, "ne")
        y += m["head"] + m["head_bar"]
        self.bar(d, x, y, w, m["bar"], m["bar_r"], m["tick_over"], fill, tx)
        self.caption(d, x, y + m["bar"] + m["bar_cap"], w, tx, sub)

    def caption(self, d, x, y, w, tx, sub):
        m = self.m
        parts = [(s, 600 if b else 400, tx if b else sub) for s, b in d["cap"]]
        tw = sum(self.font("fs_cap", k).measure(s) for s, k, _ in parts)
        # 시간 글자는 선 바로 아래 가운데. 가장자리에서는 안쪽으로 밀어 넣고, 선이 없으면 오른쪽 끝
        q = x + (w - tw if d["t"] is None else max(0, min(w - tw, round(w * d["t"] / 100 - tw / 2))))
        for s, k, color in parts:
            self.text(q, self.mid(y, m["cap"], "fs_cap", k), s, "fs_cap", k, color)
            q += self.font("fs_cap", k).measure(s)

    def row_mid(self, i, d):
        """접은 줄과 펼친 줄 사이의 모습. 같은 막대와 글자가 자리와 크기를 옮겨 가고,
        펼친 창에만 있는 것은 배경색에서 떠오른다. 글자 크기는 픽셀 단위로 바뀐다."""
        m, c, (v, vx, vy) = self.m, self.c, self.v
        fill, num, pct, tx, sub = self.colors(d)
        X, Y = (lambda a, b: round(a + (b - a) * vx)), (lambda a, b: round(a + (b - a) * vy))
        S = lambda a, b: round(m[a] + (m[b] - m[a]) * v)
        asc = lambda size, k: self.font(size, k).metrics("ascent")
        y = Y(m["f_pad_y"] + i * (m["f_row"] + m["f_gap"]),
              m["pad_top"] + i * (m["head"] + m["head_bar"] + m["bar"] + m["bar_cap"] + m["cap"] + m["sep"]))
        # 글자는 밑선을 옮겨 가며 맞춘다. f: 접은 줄에서 쓰는 글꼴
        top = lambda f, size, k: y + Y(self.mid(0, m["f_row"], f, k) + asc(f, k), m["base"]) - asc(size, k)
        n = S("fs_f_name", "fs_name")
        self.text(X(m["f_pad_x"], m["pad_x"]), top("fs_f_name", n, 600), d["name"], n, 600, mix(tx, sub, v))
        x, w = X(m["f_pad_x"] + m["f_lab"], m["pad_x"]), X(m["f_bar"], m["w"] - 2 * m["pad_x"])
        by, bh = y + Y((m["f_row"] - m["f_bar_h"]) // 2, m["head"] + m["head_bar"]), Y(m["f_bar_h"], m["bar"])
        r = Y(m["f_bar_r"], m["bar_r"])
        self.bar(d, x, by, w, bh, r, Y(m["f_tick_over"], m["tick_over"]), fill, tx)
        right = X(m["f_w"] - m["f_pad_x"], m["w"] - m["pad_x"])
        if d["num"] is None:
            n, pad, a, b = S("fs_f_badge", "fs_badge"), X(m["f_badge_pad"], m["badge_pad"]), self.t("credit"), self.t("credit_more")
            f, bt, bh2 = self.font(n, 600), y + Y(0, (m["head"] - m["badge"]) // 2), Y(m["f_row"], m["badge"])
            bw = X(self.font("fs_f_badge", 600).measure(a) + 2 * m["f_badge_pad"],
                   self.font("fs_badge", 600).measure(a + b) + 2 * m["badge_pad"])
            self.picture(right - bw, bt, bw, bh2, r, c["crs"], c["win"])
            q = right - bw + pad
            self.text(q, self.mid(bt, bh2, n, 600), a, n, 600, c["crst"])
            self.text(q + f.measure(a), self.mid(bt, bh2, n, 600), b, n, 600, mix(c["crst"], c["crs"], vx))
            self.cv.create_rectangle(right, bt, m["w"], bt + bh2, fill=c["win"], width=0)   # 아직 좁은 칸 밖으로 나온 글자를 가린다
        else:
            n, t = S("fs_f_num", "fs_num"), lambda size, k: top("fs_f_num", size, 700) + asc(size, 700) - asc(size, k)
            old = d["st"] == "stale" and d["num"] != "–"     # 접은 창에서는 "–"로 감췄던 옛 숫자
            if old or d["num"] == "–":
                self.text(right, t(n, 700), "–", n, 700, mix(num, c["win"], 1 - v if old else 1), "ne")
            if d["num"] != "–":
                a, p, k = v if old else 1, S("fs_f_num", "fs_pct"), 700 if v < .5 else 600
                self.text(right, t(p, k), "%", p, k, mix(mix(pct, num, v), c["win"], a), "ne")
                self.text(right - self.font(p, k).measure("%") - X(0, m["tick_halo"]), t(n, 700), d["num"], n, 700,
                          mix(num, c["win"], a), "ne")
        self.caption(d, x, by + bh + Y(0, m["bar_cap"]), w, mix(tx, c["win"], vx), mix(sub, c["win"], vx))

    def row_folded(self, i, d):
        m = self.m
        fill, num, _, tx, sub = self.colors(d)
        y = m["f_pad_y"] + i * (m["f_row"] + m["f_gap"])
        self.text(m["f_pad_x"], self.mid(y, m["f_row"], "fs_f_name", 600), d["name"], "fs_f_name", 600, sub)
        x = m["f_pad_x"] + m["f_lab"]
        self.bar(d, x, y + (m["f_row"] - m["f_bar_h"]) // 2, m["f_bar"], m["f_bar_h"], m["f_bar_r"], m["f_tick_over"], fill, tx)
        right = m["f_w"] - m["f_pad_x"]
        if d["num"] is None:
            self.badge(right, y, m["f_row"], self.t("credit"), "fs_f_badge", m["f_badge_pad"], m["f_bar_r"])
        else:
            s = "–" if d["st"] == "stale" else d["num"] + "%"   # 접은 창에는 읽은 시각을 적을 자리가 없어 옛 숫자를 감춘다
            self.text(right, self.mid(y, m["f_row"], "fs_f_num", 700), s, "fs_f_num", 700, num, "ne")


def main():
    try:
        user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except AttributeError:
        pass
    mutex = kernel32.CreateMutexW(None, False, "gpt-limit-monitor")
    if ctypes.get_last_error() == 183:               # 이미 떠 있으면 그 창을 앞으로 꺼내고 끝낸다
        h = user32.FindWindowW(None, TITLE)
        if h:
            user32.SetWindowPos(h, -1, 0, 0, 0, 0, 0x13)
            if not load_settings(SETTINGS)["topmost"]:
                user32.SetWindowPos(h, -2, 0, 0, 0, 0, 0x13)
        return
    App().root.mainloop()
    del mutex


def check_installation(online):
    """점검 결과는 종료 코드로만 반환하고 계정 정보나 잔량을 기록하지 않는다."""
    try:
        root = tk.Tk()
        root.withdraw()
        root.destroy()
        if not online:
            return 0
        week = read_limits().get(10080)
        if not week:
            return 2
    except Exception:
        return 1
    try:
        now = time.time()
        notice = planner.fetch_notice(now)
        planner.plan(notice, 6, now, week)
        return 0
    except Exception:
        return 3


if __name__ == "__main__":
    if sys.argv[1:] in (["--check"], ["--check-online"]):
        sys.exit(check_installation(sys.argv[1] == "--check-online"))
    main()
