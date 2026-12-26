"""공개 예고로 소진 목표를 계산한다. 실제 잔량과 정기 초기화 시각은 건드리지 않는다."""
import html
import json
import os
import re
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

FEED = "https://raw.githubusercontent.com/PengZoneLab/thsottiaux-Tibo-x-monitor/master/latest.md"
PROFILE = "https://x.com/thsottiaux"
OEMBED = "https://publish.twitter.com/oembed"
SEARCH = "https://api.x.com/2/tweets/search/recent"
POLL_SEC = 15 * 60
MARGINS = (1, 3, 6, 12)
ZONES = {"pst": -8, "pdt": -7, "utc": 0, "gmt": 0}
RESET = r"(?:the |second |next |another )?(?:(?:codex|usage|rate|weekly) )?(?:limits? )?resets?"
VERB = r"(?: (?:lands?|landing|will land|coming|will happen|will be applied))?"
AT = re.compile(RESET + VERB + r" (tomorrow |today )?(?:by|before|at) "
                r"(1[0-2]|0?[1-9])(?::([0-5]\d))? *(am|pm) +(pst|pdt|utc|gmt)( today| tomorrow)?$")
WITHIN = re.compile(RESET + VERB + r" (?:within|in) (?:the next )?(\d{1,2}) (hours?|hrs?|minutes?|mins?)$")


def parse_deadline(text, posted):
    """시각이 분명한 짧은 예고만 처리한다. 날짜는 글을 쓴 시점의 해당 시간대 기준."""
    for sentence in re.split(r"[.!\n]", text.lower()):
        sentence = " ".join(sentence.split())
        m = WITHIN.fullmatch(sentence)
        if m:
            seconds = int(m[1]) * (3600 if m[2].startswith("h") else 60)
            if 0 < seconds <= 48 * 3600:
                return posted + seconds
        m = AT.fullmatch(sentence)
        if m and not (m[1] and m[6]):
            zone = timezone(timedelta(hours=ZONES[m[5]]))
            dt = datetime.fromtimestamp(posted, zone)
            hour = int(m[2]) % 12 + 12 * (m[4] == "pm")
            dt = dt.replace(hour=hour, minute=int(m[3] or 0), second=0, microsecond=0)
            if (m[1] or m[6] or "").strip() == "tomorrow":
                dt += timedelta(days=1)
            if dt.timestamp() > posted:
                return int(dt.timestamp())


def posted_at(post):
    # X Snowflake의 상위 비트가 게시 시각이다. 조회 날짜로 '내일'을 계산하면 매일 밀린다.
    return ((int(post) >> 22) + 1288834974657) // 1000


def read_url(url, headers=None):
    req = urllib.request.Request(url, headers={"Cache-Control": "no-cache"})
    for key, value in (headers or {}).items():
        req.add_unredirected_header(key, value)
    with urllib.request.urlopen(req, timeout=8) as response:
        raw = response.read(256 * 1024 + 1)
    if len(raw) > 256 * 1024:
        raise ValueError("Response too large")
    return raw.decode("utf-8")


def candidate_ids(markdown, now):
    # 공개 기록은 주소를 찾는 데만 쓴다. 인용글과 답글의 원글은 제외한다.
    links = re.findall(r"(?m)^\*\*Link\*\*: https://x\.com/thsottiaux/status/([0-9]{19})\s*$", markdown)
    if not links:
        raise ValueError("No post links in archive")
    return sorted({p for p in links if posted_at(p) <= now}, reverse=True)[:6]


def x_text(post):
    url = PROFILE + "/status/" + post
    query = urllib.parse.urlencode({"url": url, "omit_script": "true", "hide_thread": "true"})
    data = json.loads(read_url(OEMBED + "?" + query))
    if data.get("author_url") != PROFILE or data.get("url") != url:
        raise ValueError("Post or author mismatch")
    body = re.search(r"<p\b[^>]*>(.*?)</p>", data["html"], re.S)
    if not body:
        raise ValueError("No post text")
    return html.unescape(re.sub(r"<[^>]*>", " ", body[1]))


def search_x(token):
    # 전용 환경 변수를 명시한 경우에만 과금 가능한 X 검색 API를 사용한다.
    params = {"query": "from:thsottiaux reset -is:retweet", "max_results": 10, "sort_order": "recency"}
    data = json.loads(read_url(SEARCH + "?" + urllib.parse.urlencode(params),
                               {"Authorization": "Bearer " + token}))
    if data.get("errors") or "meta" not in data:
        raise ValueError("X search incomplete")
    return {p["id"]: p["text"] for p in data.get("data", []) if re.fullmatch(r"[0-9]{19}", p["id"])}


def fetch_notice(now, current=None):
    token = os.environ.get("GPT_LIMIT_MONITOR_X_BEARER_TOKEN")
    if token:
        posts = search_x(token)
    else:
        ids = candidate_ids(read_url(FEED), now)
        # 최근 글과 48시간 이내의 후보를 X에서 직접 읽는다. 오래된 목록도 최신 글은 다시 확인한다.
        if not ids:
            raise ValueError("No past posts")
        posts = {p: None for p in ids if p == ids[0] or posted_at(p) >= now - 48 * 3600}
    if current and current[0] and current[1] > now:
        posts.setdefault(current[0], None)
    error = None
    for post in sorted(posts, reverse=True):
        try:
            text = posts[post] if posts[post] is not None else x_text(post)
        except (OSError, ValueError, KeyError) as exc:
            error = exc
            continue
        posted = posted_at(post)
        if now - 48 * 3600 <= posted <= now:
            deadline = parse_deadline(text, posted)
            if deadline and deadline > now:
                return [post, deadline]
    if error:
        raise error


def valid_notice(v):
    return (isinstance(v, list) and len(v) == 2 and isinstance(v[0], str)
            and (v[0] == "" or re.fullmatch(r"[0-9]{19}", v[0]))
            and type(v[1]) is int and 0 < v[1] < 4102444800)


def plan(notice, hours, now, week):
    """잔량이 있으면 정기 초기화와 유효한 예고 중 빠른 시각을 사용한다."""
    if not week or week[0] <= 0 or (not week[2] and week[1] <= now):
        return None, None
    if notice and now < notice[1] and (week[2] or notice[1] < week[1]):
        return notice[1] - hours * 3600, "goal" if notice[0] else "custom"
    if not week[2]:
        return week[1] - hours * 3600, "weekly_goal"
    return None, None
