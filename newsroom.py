"""Source-attributed daily news briefing."""
import argparse, datetime as dt, email.utils, html, json, re
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlparse

FEEDS = {
 "india": ["https://feeds.bbci.co.uk/news/world/asia/india/rss.xml", "https://indianexpress.com/section/india/feed/"],
 "global": ["https://feeds.bbci.co.uk/news/world/rss.xml", "https://www.theguardian.com/world/rss"],
}

def plain(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()

def parse_feed(data, now):
    out = []
    for item in ET.fromstring(data).findall(".//item"):
        title = plain(item.findtext("title"))
        link = (item.findtext("link") or "").strip()
        try:
            published = email.utils.parsedate_to_datetime(item.findtext("pubDate"))
            if published.tzinfo is None:
                published = published.replace(tzinfo=dt.timezone.utc)
            age = (now - published).total_seconds()/3600
        except (TypeError, ValueError, OverflowError):
            continue
        if not title or urlparse(link).scheme != "https" or not -1 <= age <= 48:
            continue
        out.append(dict(title=title, url=link, description=plain(item.findtext("description"))[:400],
                        published=published.isoformat(), age_hours=round(age, 2), source=urlparse(link).hostname))
    return out

def rank(items, limit=8):
    selected, seen = [], set()
    for item in sorted(items, key=lambda x: x["age_hours"]):
        words = set(re.findall(r"[a-z0-9]+", item["title"].lower()))
        if len(words)<3 or item["url"] in seen:
            continue
        if any(len(words & prev)/max(1,len(words | prev))>.55 for _,prev in selected):
            continue
        seen.add(item["url"])
        selected.append((item, words))
    return [item for item,_ in selected[:limit]]

def research(region):
    items, errors = [], []
    for url in FEEDS[region]:
        try:
            req = urllib.request.Request(url, headers={"User-Agent":"NewsStudio/1.0"})
            with urllib.request.urlopen(req, timeout=25) as response:
                items.extend(parse_feed(response.read(5000000), dt.datetime.now(dt.timezone.utc)))
        except Exception as exc:
            errors.append(f"{url}: {type(exc).__name__}")
    selected = rank(items)
    if not selected:
        raise RuntimeError("No fresh source-backed stories: " + "; ".join(errors))
    return selected, errors

def script(items):
    # Extractive, attributed narration; no invented facts or quotes.
    return [dict(s, narration=f"According to {s['source'].removeprefix('www.')}, {s['title']}. " + s['description']) for s in items]

def metadata(region, stories):
    return {"title":f"{region.title()} News Brief: {stories[0]['title']}"[:100],
            "description":"Source-attributed news briefing.\n\n"+"\n".join(f"{s['title']} — {s['url']}" for s in stories),
            "hashtags":["#News", "#India" if region=="india" else "#WorldNews", "#Shorts"],
            "thumbnail_text":region.upper()+" NEWS BRIEF"}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--region", choices=FEEDS, required=True)
    p.add_argument("--output", default="output")
    args=p.parse_args()
    out=Path(args.output)/args.region
    out.mkdir(parents=True, exist_ok=True)
    stories, errors=research(args.region)
    stories=script(stories)
    (out/"stories.json").write_text(json.dumps({"stories":stories,"feed_errors":errors},indent=2))
    (out/"metadata.json").write_text(json.dumps(metadata(args.region,stories),indent=2))
    from news_render import render
    render(args.region, stories, out)
    from news_review import review
    result=review(args.region, stories, out)
    if result.get("status")=="failed" or result.get("pass") is False:
        raise RuntimeError("Editorial review failed; inspect editorial-review.json before publishing")

if __name__=="__main__":
    main()
