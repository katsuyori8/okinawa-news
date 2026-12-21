"""Collect headlines from the feeds listed in feeds.json and save them to news.json."""
import calendar
import json
from datetime import datetime, timezone
from pathlib import Path

import feedparser

FEEDS_FILE = Path("feeds.json")
OUTPUT_FILE = Path("news.json")
MAX_ITEMS = 200
USER_AGENT = "Mozilla/5.0 (compatible; OkinawaNewsBot/1.0)"


def to_iso(entry):
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if parsed:
        moment = datetime.fromtimestamp(calendar.timegm(parsed), tz=timezone.utc)
    else:
        moment = datetime.now(timezone.utc)
    return moment.isoformat()


def load_existing():
    if not OUTPUT_FILE.exists():
        return []
    try:
        data = json.loads(OUTPUT_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    return data if isinstance(data, list) else []


def main():
    feeds = json.loads(FEEDS_FILE.read_text(encoding="utf-8"))
    items = {item["link"]: item for item in load_existing()}

    for feed in feeds:
        result = feedparser.parse(feed["url"], agent=USER_AGENT)
        if not result.entries:
            print(f"WARNING: no articles from {feed['name']} ({feed['url']})")
            continue
        for entry in result.entries:
            link = entry.get("link")
            title = (entry.get("title") or "").strip()
            if not link or not title or link in items:
                continue
            items[link] = {
                "title": title,
                "link": link,
                "source": feed["name"],
                "published": to_iso(entry),
            }
        print(f"OK: {feed['name']} ({len(result.entries)} articles in feed)")

    newest_first = sorted(items.values(), key=lambda i: i["published"], reverse=True)
    OUTPUT_FILE.write_text(
        json.dumps(newest_first[:MAX_ITEMS], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Saved {min(len(newest_first), MAX_ITEMS)} articles to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
