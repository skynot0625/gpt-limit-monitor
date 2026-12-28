"""Read-only Antigravity quota and public announcements. Never read account credentials."""
import html
import json
import os
import re
import subprocess
import time
from datetime import datetime
import urllib.parse
import urllib.request
from pathlib import Path
import reset_planner as planner

NEWS = "https://aimodeldb.com/news"
TRACKER = "https://yidinghuiziyou.com/en/ai/antigravity-reset/"
LINK = re.compile(r"https://x\.com/(_mohansolo|antigravity)/status/([0-9]{19})(?!\d)")


def cli():
    base = Path(os.environ["LOCALAPPDATA"])
    for path in [base / "agy/bin/agy.exe", base / "Microsoft/WinGet/Links/agy.exe",
                 *base.glob("Microsoft/WinGet/Packages/Google.AntigravityCLI_*/agy.exe")]:
        if path.is_file():
            return str(path)
    raise FileNotFoundError("Antigravity CLI")


def parse_usage(output):
    for line in output.splitlines():
        cols = [v.strip() for v in line.split("\t")]
        if len(cols) != 4 or "gemini" not in cols[0].lower() or "weekly" not in cols[1].lower():
            continue
        if "remaining" not in cols[1].lower() or not cols[2].endswith("%"):
            continue
        pct = float(cols[2][:-1])
        dt = datetime.fromisoformat(cols[3].replace("Z", "+00:00"))
        if 0 <= pct <= 100 and dt.tzinfo:
            return pct, dt.timestamp()
    raise ValueError("Weekly quota unavailable")


def usage():
    result = subprocess.run([cli(), "usage"], cwd=os.environ["LOCALAPPDATA"], timeout=55,
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            encoding="utf-8", errors="replace", check=True,
                            creationflags=subprocess.CREATE_NO_WINDOW)
    return parse_usage(result.stdout)


def valid_post(value):
    return isinstance(value, str) and bool(LINK.fullmatch(value))


def public_index(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; LimitMonitor/1.0)"})
    with urllib.request.urlopen(req, timeout=9) as response:
        return response.read(1024 * 1024).decode("utf-8")


def reset_post(url):
    if not valid_post(url):
        raise ValueError("Bad post URL")
    params = urllib.parse.urlencode(dict(url=url, omit_script="true", hide_thread="true"))
    record = json.loads(planner.read_url(planner.OEMBED + "?" + params))
    if record.get("url") != url or record.get("author_url") != url.split("/status/")[0]:
        raise ValueError("Unexpected author")
    body = re.search(r"<p\b[^>]*>(.*?)</p>", record["html"], re.S)
    if not body:
        raise ValueError("Missing text")
    message = html.unescape(re.sub(r"<[^>]*>", " ", body[1])).lower()
    return (bool(re.search(r"\b(reset(?:s|ting)?|refresh(?:es|ed|ing)?|replenish\w*)\b", message))
            and bool(re.search(r"\b(quotas?|limits?|usage|credits?)\b", message))
            and ("antigravity" in message or "/antigravity/" in url))


def find_post(now, previous=""):
    # Use the public index only to discover URLs. Verify the text and author on X.
    links = set()
    index_ok = False
    for source in (TRACKER, NEWS):
        try:
            page = public_index(source)
            found = {m[0] for m in LINK.finditer(page)}
            if not found and not (source == NEWS and "https://x.com/" in page and "/news/" in page):
                continue
            index_ok = True
            links.update(found)
            if source == NEWS:
                slugs = re.findall(r'href="/news/([a-z0-9-]*antigravity[a-z0-9-]*)"', page)
                for slug in list(dict.fromkeys(slugs))[:4]:
                    if re.search(r"quota|reset|limit|refresh", slug):
                        links.update(m[0] for m in LINK.finditer(public_index(NEWS + "/" + slug)))
        except (OSError, ValueError):
            continue
    if not index_ok:
        raise ValueError("Indexes unavailable")
    if valid_post(previous):
        links.add(previous)
    def stamp(url):
        return planner.posted_at(url.rsplit("/", 1)[1])
    failed = False
    for url in sorted(links, key=lambda url: int(url.rsplit("/", 1)[1]), reverse=True)[:12]:
        if now - 14 * 86400 <= stamp(url) <= now:
            try:
                match = reset_post(url)
            except (OSError, ValueError, KeyError):
                failed = True
                continue
            if match:
                if failed and url == previous:
                    raise ValueError("Newer post unavailable")
                return url
    if failed:
        raise ValueError("X unavailable")
    return ""
