"""Refresh both checked-in profile SVGs. Run with Python 3.11+; no packages needed."""

import json
import os
import re
from datetime import UTC, date, datetime, timedelta
from html.parser import HTMLParser
from pathlib import Path
from time import sleep
from urllib.request import Request, urlopen

from render import draw

OWNER = "yellowcooln"
API = "https://api.github.com/"
GRID = f"https://github.com/users/{OWNER}/contributions"
OUTPUTS = ("yellowcooln-activity.svg", "yellowcooln-activity-small.svg")


def get(url):
    api = url.startswith(API)
    request = Request(
        url,
        headers={
            "Accept": "application/vnd.github+json" if api else "text/html",
            "User-Agent": "yellowcooln-profile/1.0",
        },
    )
    # Keep the calendar anonymous. Only send the Actions token to the REST API.
    if api and (token := os.getenv("PROFILE_TOKEN")):
        request.add_unredirected_header("Authorization", f"Bearer {token}")
    for attempt in range(3):
        try:
            with urlopen(request, timeout=15) as response:
                return response.read(), response.headers.get("Link", "")
        except OSError:
            if attempt == 2:
                raise
            sleep(2**attempt)


def pages(path):
    url = f"{API}{path}?per_page=100"
    seen, ids = set(), set()
    while url:
        if not url.startswith(API) or url in seen:
            raise ValueError("Invalid pagination link")
        seen.add(url)
        raw, links = get(url)
        rows = json.loads(raw)
        if not isinstance(rows, list):
            raise TypeError("Expected a GitHub collection")
        for row in rows:
            if row["id"] not in ids:
                ids.add(row["id"])
                yield row
        match = re.search(r'<([^>]+)>;\s*rel="next"', links)
        url = match[1] if match else ""


def totals():
    result = {"stars": 0, "forks": 0, "releases": 0, "projects": 0}
    # The public user endpoint defaults to repositories owned by this account.
    for repo in pages(f"users/{OWNER}/repos"):
        if (
            repo["private"]
            or repo["archived"]
            or repo["fork"]
            or repo["name"].casefold() == OWNER
            or repo["full_name"].partition("/")[0].casefold() != OWNER
        ):
            continue
        result["projects"] += 1
        result["stars"] += repo["stargazers_count"]
        result["forks"] += repo["forks_count"]
        result["releases"] += sum(
            1
            for item in pages(f"repos/{repo['full_name']}/releases")
            if item["published_at"] and not item["draft"] and not item["prerelease"]
        )
    if not result["projects"]:
        raise ValueError("Empty project list; keeping the last good images")
    return result


class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if tag == "td" and "data-date" in fields and "data-level" in fields:
            self.days[date.fromisoformat(fields["data-date"])] = int(fields["data-level"])


def levels(url):
    raw, _ = get(url)
    parser = Calendar()
    parser.feed(raw.decode())
    parser.close()
    if not parser.days:
        raise ValueError("No contribution calendar received")
    return parser.days


def calendar(today):
    # Only completed Sunday-to-Saturday weeks. Never treat an absent day as a zero.
    end = today - timedelta(days=1 + (today.weekday() + 1) % 7)
    start = end - timedelta(days=363)
    days = levels(GRID)
    if start < min(days):
        # A rolling one-year window can omit the start of the oldest complete week.
        older = levels(f"{GRID}?from={start.year}-01-01&to={start.year}-12-31")
        days = older | days
    dates = [start + timedelta(days=n) for n in range(364)]
    if any(day not in days for day in dates):
        raise ValueError("Incomplete contribution calendar; keeping the last good images")
    return {"from": str(start), "through": str(end), "levels": [days[d] for d in dates]}


def refresh(root):
    stats = totals()
    history = calendar(datetime.now(UTC).date())
    print("Public projects:", stats, "Calendar through:", history["through"])
    # Finish every request and both renders before touching either file.
    outputs = [draw(stats, history, mobile=mobile) for mobile in (False, True)]
    for name, data in zip(OUTPUTS, outputs, strict=True):
        file = root / name
        if file.exists() and file.read_bytes() == data:
            continue
        temp = file.with_suffix(".svg.tmp")
        temp.write_bytes(data)
        temp.replace(file)
        print("Updated", name)


if __name__ == "__main__":
    refresh(Path(__file__).resolve().parents[2])
