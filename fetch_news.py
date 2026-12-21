"""Collect headlines from the feeds listed in feeds.json and save them to news.json.

Optional settings for each feed in feeds.json:
  "keywords": the headline must contain at least one of these words
  "exclude":  skip any article whose headline or publisher contains one of these words
"""
import calendar
import json
import re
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


def matches(text, words):
    return any(re.search(r"\b" + re.escape(word.lower()), text) for word in words)


def keep(feed, title, source):
    keywords = feed.get("keywords", [])
    if keywords and not matches(title.lower(), keywords):
        return False
    if matches(f"{title} {source}".lower(), feed.get("exclude", [])):
        return False
    return True


def split_publisher(entry, title):
    """Google News adds the publisher to the end of the headline; separate them."""
    publisher = ((entry.get("source") or {}).get("title") or "").strip()
    suffix = " - " + publisher
    if publisher and title.endswith(suffix):
        title = title[: -len(suffix)].rstrip()
    return title, publisher


def load_existing(feeds_by_name):
    """Reload saved articles, dropping any that no longer match the current feed settings."""
    if not OUTPUT_FILE.exists():
        return {}
    try:
        data = json.loads(OUTPUT_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    items = {}
    for item in data if isinstance(data, list) else []:
        feed = feeds_by_name.get(item.get("feed"))
        link, title = item.get("link"), item.get("title")
        if feed and link and title and keep(feed, title, item.get("source", "")):
            items[link] = item
    return items


def main():
    feeds = json.loads(FEEDS_FILE.read_text(encoding="utf-8"))
    items = load_existing({feed["name"]: feed for feed in feeds})

    for feed in feeds:
        result = feedparser.parse(feed["url"], agent=USER_AGENT)
        if not result.entries:
            print(f"WARNING: no articles from {feed['name']} ({feed['url']})")
            continue
        kept = 0
        for entry in result.entries:
            link = entry.get("link")
            title = (entry.get("title") or "").strip()
            if not link or not title:
                continue
            title, publisher = split_publisher(entry, title)
            source = publisher or feed["name"]
            if not keep(feed, title, source):
                continue
            items[link] = {
                "title": title,
                "link": link,
                "source": source,
                "feed": feed["name"],
                "published": to_iso(entry),
            }
            kept += 1
        print(f"OK: {feed['name']} ({len(result.entries)} in feed, {kept} kept)")

    newest_first = sorted(items.values(), key=lambda i: i["published"], reverse=True)
    OUTPUT_FILE.write_text(
        json.dumps(newest_first[:MAX_ITEMS], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Saved {min(len(newest_first), MAX_ITEMS)} articles to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
