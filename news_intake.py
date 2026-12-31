"""Conservative RSS news intake. Feed metadata is not independent fact verification."""
from dataclasses import dataclass, asdict
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from urllib.request import Request, urlopen
from urllib.parse import urlparse
import re
import xml.etree.ElementTree as ET

FEEDS = {
    "india": ["https://feeds.bbci.co.uk/news/world/asia/india/rss.xml",
              "https://www.thehindu.com/news/national/feeder/default.rss"],
    "global": ["https://feeds.bbci.co.uk/news/world/rss.xml",
               "https://www.theguardian.com/world/rss"],
}
STOP = set("the a an in on to of for and as is are at by from with after over says new news".split())

@dataclass
class Story:
    title: str
    url: str
    publisher: str
    published: str
    category: str

def tokens(title):
    return {w for w in re.findall(r"[a-z0-9]+", title.lower()) if len(w)>2 and w not in STOP}

def similar(a, b):
    x,y=tokens(a),tokens(b)
    return len(x & y)>=3 and len(x & y)/max(1,len(x | y))>=0.45

def parse_feed(data, category, now=None, max_age_hours=36):
    now=now or datetime.now(timezone.utc)
    root=ET.fromstring(data)
    stories=[]
    for item in root.findall(".//item"):
        title=(item.findtext("title") or "").strip()
        url=(item.findtext("link") or "").strip()
        date=(item.findtext("pubDate") or "").strip()
        try:
            published=parsedate_to_datetime(date)
            if published.tzinfo is None: continue
            published=published.astimezone(timezone.utc)
        except (ValueError, TypeError, OverflowError): continue
        host=urlparse(url).hostname
        if not title or not host or urlparse(url).scheme not in ("http","https"): continue
        if not timedelta(0)<=now-published<=timedelta(hours=max_age_hours): continue
        stories.append(Story(title,url,host.lower().removeprefix("www."),published.isoformat(),category))
    return stories

def collect(category):
    errors=[]
    stories=[]
    for url in FEEDS[category]:
        try:
            with urlopen(Request(url,headers={"User-Agent":"NewsStudio/1.0 RSS reader"}),timeout=20) as response:
                data=response.read(2_000_001)
            if len(data)>2_000_000: raise ValueError("feed too large")
            stories.extend(parse_feed(data,category))
        except Exception as exc:
            errors.append({"feed":url,"error":str(exc)})
    return stories,errors

def shortlist(stories, limit=8):
    """Group similar headlines from distinct hosts; similarity is only a review signal."""
    groups=[]
    for story in sorted(stories,key=lambda s:s.published,reverse=True):
        match=next((g for g in groups if similar(g[0].title,story.title)),None)
        if match is None: groups.append([story])
        elif story.publisher not in {s.publisher for s in match}: match.append(story)
    groups.sort(key=lambda g:(len({s.publisher for s in g}),g[0].published),reverse=True)
    return [{"headline":g[0].title,"category":g[0].category,
             "sources":[asdict(s) for s in g],"corroboration":"headline-match-only" if len(g)>1 else "single-source",
             "review_required":True} for g in groups[:limit]]
