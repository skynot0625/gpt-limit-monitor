# GPT Limit Monitor

A small floating window for Windows that shows what is left of the GPT 5-hour and weekly limits. Made for GPT Edu. In English or Korean, following the Windows display language.

![Expanded and collapsed windows](docs/screenshot.png)

## Requirements

- Windows 10 or 11 (tested on 11)
- Python 3 (tested on 3.12), no extra packages
- Codex desktop app for Windows, signed in

## Run

```powershell
git clone https://github.com/cyansky99/gpt-limit-monitor
cd gpt-limit-monitor
pythonw limit-monitor.pyw
```

Keep `reset_planner.py` next to the script. To start at sign-in, put a shortcut to the same command (with full paths) in `shell:startup`.

## Use

| Action | Result |
|---|---|
| Click | Expand or collapse |
| Double-click | Move back to the bottom right |
| Drag | Move |
| Right-click | Refresh, refresh interval, theme, language, always on top, quit |

## Read

- Filled bar: amount left. Vertical line: time left until the reset.
- Red: too little left for the remaining time.
- Blue: a lot left and the reset is close.
- `Credits in use`: the limit is used up, and further use spends credits.
- Only the `5h` bar is dimmed: the weekly limit (`7d`) is used up.
- Only the `7d` bar is shown: the account has no 5-hour limit (Pro, for example).
- Everything is dimmed: no new value could be read. Right-click to see why.

Values are read from the Codex app every 3 minutes. No model is called, so checking does not use the limits.

## Weekly view and early resets

When Codex reports only a weekly limit, the window shrinks to one row. Right-click **Weekly only** to override this in either direction.

Right-click **Tibo reset forecast** to enter a local time or enable X checks. Each refresh (including startup and manual refresh) checks recent posts. Even with longer quota intervals, the monitor checks every 15 minutes. It finds recent post links in an [unofficial public archive](https://github.com/PengZoneLab/thsottiaux-Tibo-x-monitor), then reads @thsottiaux's original text through X oEmbed and checks the post ID and author. No Codex data is sent. The archive can lag or omit posts. Only explicit times such as “Reset by 4pm PST tomorrow” or “Reset in 2 hours” are recognized. A question mark indicates a cached target pending verification. Manual entries take priority.

Optional direct search uses the [X Recent Search API](https://docs.x.com/x-api/posts/search-recent-posts) only when you set the dedicated GPT_LIMIT_MONITOR_X_BEARER_TOKEN environment variable. API fees may apply. No token is needed for the default mode.

If the forecast precedes the weekly reset and quota remains, both views show a local planning target and hours:minutes left. The target is 6 hours before the forecast by default (choose 1, 3, 6 or 12). A reset can arrive earlier or skip your account. The target never changes the bars or spends quota. Dismiss a forecast in the menu. It also clears at the announced time or when the running monitor sees weekly quota increase.

## License

[MIT](LICENSE). If you publish a modified version, please link to this repo.

---

# 한국어

GPT의 5시간 한도와 주간 한도가 얼마나 남았는지 보여 주는 윈도우용 플로팅 창. GPT Edu 기준으로 만들었다. 윈도우 표시 언어에 따라 한국어나 영어로 나온다.

![펼친 창과 접은 창](docs/screenshot-ko.png)

## 필요한 것

- 윈도우 10 또는 11 (11에서 시험)
- 파이썬 3 (3.12에서 시험), 추가 패키지 없음
- 윈도우용 Codex 데스크톱 앱, 로그인된 상태

## 실행

```powershell
git clone https://github.com/cyansky99/gpt-limit-monitor
cd gpt-limit-monitor
pythonw limit-monitor.pyw
```

`reset_planner.py`는 실행 파일과 같은 폴더에 둔다. 로그인할 때 실행하려면 위 명령의 경로를 절대 경로로 적은 바로 가기를 `shell:startup` 폴더에 넣는다.

## 조작

| 동작 | 결과 |
|---|---|
| 클릭 | 접기, 펼치기 |
| 더블클릭 | 오른쪽 아래 처음 자리로 돌아가기 |
| 끌기 | 옮기기 |
| 오른쪽 클릭 | 새로 읽기, 읽는 간격, 창 색, 언어, 항상 위에 두기, 끝내기 |

## 읽는 법

- 막대의 찬 길이: 남은 양. 세로선: 초기화까지 남은 시간.
- 빨강: 남은 시간에 비해 양이 모자람.
- 파랑: 많이 남았는데 곧 초기화됨.
- `크레딧 사용 중`: 한도를 다 써서, 더 쓰면 크레딧이 나감.
- 5시간 막대만 흐림: 주간 한도를 다 씀.
- 주간 막대만 보임: 5시간 한도가 없는 계정(예: Pro).
- 전체가 흐림: 새 값을 읽지 못함. 이유는 오른쪽 클릭 메뉴에 나옴.

값은 3분마다 Codex 앱에서 읽는다. 모델을 부르지 않으므로 한도를 쓰지 않는다.

## 주간 표시와 티보 리셋 예고

Codex가 주간 한도만 보내면 한 줄로 줄어든다. 오른쪽 클릭 메뉴의 **주간만 표시**에서 직접 켜거나 끌 수 있다.

**티보 리셋 예고**에서 현지 시각을 직접 입력하거나 X 자동 확인을 켠다. 시작할 때와 매번 한도를 새로 읽을 때(수동 포함) 확인한다. 한도 조회 간격이 길어도 15분마다 확인한다. [비공식 공개 기록](https://github.com/PengZoneLab/thsottiaux-Tibo-x-monitor)에서 최근 글 주소를 찾고 X oEmbed에서 @thsottiaux의 글을 직접 읽어 작성자와 게시물 ID를 확인한다. Codex 정보는 외부로 보내지 않는다. 기록이 늦거나 빠질 수 있다. “Reset by 4pm PST tomorrow”, “Reset in 2 hours”처럼 시각이 분명한 일부 영어 표현만 인식한다. 목표에 물음표가 있으면 아직 재확인하지 못한 이전 값이다. 직접 입력한 시각이 우선한다.

전용 환경 변수 GPT_LIMIT_MONITOR_X_BEARER_TOKEN을 지정했을 때만 [X 최근 게시물 검색 API](https://docs.x.com/x-api/posts/search-recent-posts)를 사용한다. API 요금이 발생할 수 있다. 기본 방식은 토큰 없이 동작한다.

예고가 주간 초기화보다 빠르고 잔량이 있으면 접어도 소진 목표 시각과 남은 시간(시:분)이 보인다. 기본 목표는 예고보다 6시간 전이며 1·3·6·12시간 중에 고를 수 있다. 실제 초기화는 더 빠르거나 해당 계정에 적용되지 않을 수 있다. 막대는 계속 Codex 값을 쓰며 자동으로 한도를 소모하지 않는다. 이번 예고는 메뉴에서 숨길 수 있다. 예고 시각이 지나거나 실행 중 주간 잔량이 늘어나면 자동으로 지워진다.

## 라이선스

[MIT](LICENSE). 고친 버전을 공개할 때는 이 repo의 링크를 적어 주세요.
