"""Source-backed news research, ranking and conservative narration."""
import argparse, datetime as dt, email.utils, html, json, re, urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

FEEDS = {
 "india": [
  "https://feeds.bbci.co.uk/news/world/asia/india/rss.xml",
  "https://indianexpress.com/section/india/feed/",
  "https://www.thehindu.com/news/national/feeder/default.rss",
  "https://www.ndtv.com/rss/india",
  "https://news.google.com/rss/search?q=India+news+when%3A1d&hl=en-IN&gl=IN&ceid=IN%3Aen",
 ],
 "global": [
  "https://feeds.bbci.co.uk/news/world/rss.xml",
  "https://www.theguardian.com/world/rss",
  "https://rss.nytimes.com/services/xml/rss/nyt/World.xml",
  "https://feeds.bbci.co.uk/news/business/rss.xml",
  "https://news.google.com/rss/search?q=world+news+when%3A1d&hl=en-US&gl=US&ceid=US%3Aen",
 ],
}
TRUST={"bbc.co.uk":1.0,"bbc.com":1.0,"theguardian.com":.95,"nytimes.com":.95,
       "indianexpress.com":.9,"thehindu.com":.95,"ndtv.com":.85,"reuters.com":1.0,"apnews.com":1.0,"aljazeera.com":.9,"dw.com":.9,"npr.org":.9}
IMPORTANT=("government","court","election","minister","policy","india","world","war","ceasefire",
 "climate","storm","earthquake","health","hospital","economy","business","technology",
 "school","education","space","security","police","supreme","parliament","president",
 "prime minister","cricket","football","trade","budget","tax","railway","flight")

def plain(s):
    return re.sub(r"\s+"," ",html.unescape(re.sub(r"<[^>]+>"," ",s or ""))).strip()

def parse_feed(data, now):
    out=[]
    root=ET.fromstring(data)
    for item in root.findall(".//item"):
        title=plain(item.findtext("title"))
        link=(item.findtext("link") or "").strip()
        desc=item.findtext("description") or ""
        if not plain(desc):
            for child in item:
                if child.tag.lower().endswith(("encoded","description")) and plain(child.text):
                    desc=child.text; break
        try:
            published=email.utils.parsedate_to_datetime(item.findtext("pubDate"))
            if published.tzinfo is None: published=published.replace(tzinfo=dt.timezone.utc)
            age=(now-published).total_seconds()/3600
        except (TypeError,ValueError,OverflowError):
            continue
        source_el=item.find("source")
        source_url=source_el.attrib.get("url","") if source_el is not None else ""
        domain=(urlparse(source_url).hostname or urlparse(link).hostname or "").lower()
        source_name=plain(source_el.text) if source_el is not None else domain
        if not title or urlparse(link).scheme!="https" or not -1<=age<=36: continue
        out.append(dict(title=title,url=link,description=plain(desc)[:700],
          published=published.isoformat(),age_hours=round(age,2),source=domain,source_name=source_name))
    return out


class MetaSummary(HTMLParser):
    def __init__(self):
        super().__init__();self.values=[]
    def handle_starttag(self,tag,attrs):
        if tag.lower()!="meta":return
        a={k.lower():v for k,v in attrs}
        key=(a.get("name") or a.get("property") or "").lower()
        if key in ("description","og:description","twitter:description") and a.get("content"):
            self.values.append(plain(a["content"]))

def article_summary(url):
    try:
        req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 (compatible; NewsStudio/1.0)"})
        with urllib.request.urlopen(req,timeout=8) as response:
            if "text/html" not in response.headers.get("Content-Type",""):return ""
            data=response.read(1000000).decode("utf-8","replace")
        parser=MetaSummary();parser.feed(data)
        return next((x for x in parser.values if len(x)>50), "")[:500]
    except Exception:
        return ""

def similarity(a,b):
    wa=set(re.findall(r"[a-z0-9]+",a.lower()))-{"the","and","for","from","with","after","before","says"}
    wb=set(re.findall(r"[a-z0-9]+",b.lower()))-{"the","and","for","from","with","after","before","says"}
    return len(wa&wb)/max(1,len(wa|wb))

def rank(items,limit=8):
    groups=[]
    for item in sorted(items,key=lambda x:x["age_hours"]):
        match=next((g for g in groups if similarity(item["title"],g[0]["title"])>.48),None)
        if match:
            if item["source"] not in [x["source"] for x in match]:
                match.append(item)
        else: groups.append([item])
    ranked=[]
    for group in groups:
        best=max(group,key=lambda x:TRUST.get(x["source"].removeprefix("www."),.55))
        age=max(0,best["age_hours"])
        fresh=max(0,1-age/36)
        importance=sum(1 for word in IMPORTANT if word in best["title"].lower())
        detail=min(1,len(best["description"])/350)
        diversity=min(1,len({x["source"] for x in group})/2)
        score=round(35*fresh+25*min(1,importance/3)+20*detail+10*diversity+10*TRUST.get(best["source"].removeprefix("www."),.55),2)
        best=dict(best,score=score,corroborating_sources=sorted({x["source"] for x in group}),
                  corroboration_count=len({x["source"] for x in group}))
        ranked.append(best)
    ranked.sort(key=lambda x:(-x["score"],x["age_hours"]))
    # Avoid letting one publisher dominate the briefing when alternatives exist.
    selected=[];counts={};remaining=[]
    for item in ranked:
        source=item["source"]
        if counts.get(source,0)<3:
            selected.append(item);counts[source]=counts.get(source,0)+1
        else:remaining.append(item)
    # If only one publisher was available, use its remaining unique stories rather than returning an empty brief.
    if len(counts)<=1 and len(selected)<limit:selected.extend(remaining[:limit-len(selected)])
    return selected[:limit]

def research(region):
    items,errors=[],[]
    for url in FEEDS[region]:
        try:
            req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 (compatible; NewsStudio/1.0)"})
            with urllib.request.urlopen(req,timeout=20) as response:
                items.extend(parse_feed(response.read(5000000),dt.datetime.now(dt.timezone.utc)))
        except Exception as exc: errors.append(f"{url}: {type(exc).__name__}")
    selected=rank(items)
    if selected:
        # Enrich missing feed summaries before checking figures and claim overlap.
        for story in selected:
            if not story.get("description"):
                story["description"]=article_summary(story["url"])
        from factcheck import corroborate
        selected=corroborate(selected)
    if not selected: raise RuntimeError("No fresh source-backed stories: "+"; ".join(errors))
    return selected,errors

def story_warnings(stories):
    warnings=[]
    sources={s.get("source","unknown") for s in stories}
    if len(sources)<3:
        warnings.append(f"Only {len(sources)} distinct publisher domains in selected stories.")
    for i,s in enumerate(stories,1):
        if s.get("fact_check_status")!="cross_publisher_match":
            warnings.append(f"Story {i} lacks independent claim corroboration; human verification recommended.")
        if not s.get("description"):
            warnings.append(f"Story {i} has no publisher summary.")
    return warnings

def make_hook(region,stories):
    lead=stories[0]["title"]
    candidates=[
      f"Here is what matters in {region.title()} news today.",
      f"First, the headline: {lead}.",
      f"Your {region.title()} news briefing starts here."
    ]
    # Prefer short, clear and specific; this is an editorial heuristic, not a virality prediction.
    def score(s):
        return (12 if len(s.split())<=12 else 0)+(8 if any(c.isdigit() for c in s) else 0)+(6 if ":" in s else 0)-max(0,len(s)-100)/10
    return max(candidates,key=score)

def script(items):
    result=[]
    for s in items:
        attribution=f"According to {s['source'].removeprefix('www.')}, "
        body=s["description"]
        if not body: body="The available feed provides the headline but no further verified detail. See the linked report for the full story."
        sources=s.get("corroborating_sources",[s["source"]])
        count=s.get("corroboration_count",len(set(sources)))
        corroboration=("This report is also listed by "+", ".join(sources)+". "
                       if count>1 else "This is currently a single-source report. ")
        result.append(dict(s,narration=(attribution+s["title"]+". "+body+" "+corroboration).strip()))
    return result

def metadata(region,stories,hook):
    return {"title":f"{region.title()} News Brief: {stories[0]['title']}"[:100],
      "description":"Source-attributed news briefing. Verify developing stories with the linked publishers.\nOPENING_HOOK: "+hook+"\n\n"+
      "\n".join(f"{s['title']} — {s['url']}" for s in stories),
      "hashtags":["#News","#India" if region=="india" else "#WorldNews","#Shorts"],
      "thumbnail_text":region.upper()+" NEWS BRIEF","opening_hook":hook,
      "keywords":[region+" news","daily news","breaking news","news explained"]}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--region",choices=FEEDS,required=True);p.add_argument("--output",default="output")
    a=p.parse_args();out=Path(a.output)/a.region;out.mkdir(parents=True,exist_ok=True)
    stories,errors=research(a.region)
    from feedback import apply_feedback
    stories=apply_feedback(stories,out/"strategy-memory.json")
    narrations,hook,script_engine=__import__("script_agent").generate(a.region,stories,out/"strategy-memory.json")
    stories=[dict(s,narration=narrations[i]) for i,s in enumerate(stories)]
    warnings=story_warnings(stories)
    (out/"story-quality.json").write_text(json.dumps({"warnings":warnings,"publisher_domains":sorted({s.get("source","unknown") for s in stories}),"stories_selected":len(stories)},indent=2),encoding="utf-8")
    (out/"stories.json").write_text(json.dumps({"stories":stories,"feed_errors":errors,"opening_hook":hook,"script_engine":script_engine},indent=2),encoding="utf-8")
    (out/"metadata.json").write_text(json.dumps(metadata(a.region,stories,hook),indent=2),encoding="utf-8")
    from news_render import render
    rendered=render(a.region,stories,out,hook) or stories
    from news_review import review
    result=review(a.region,rendered,out)
    if result.get("status")=="failed":
        raise RuntimeError("Editorial review unavailable; inspect editorial-review.json")
    if result.get("pass") is False:
        # Repair only identified story segments. Unknown/global defects require a full
        # conservative pass; unchanged audio and encoded segments are content-cached.
        indices=result.get("story_indices",[])
        valid=isinstance(indices,list) and indices and all(type(i) is int and 1<=i<=len(stories) for i in indices)
        affected=set(indices) if valid else set(range(1,len(stories)+1))
        fallback=script(stories)
        stories=[dict(fallback[i-1],repair_vector=True) if i in affected else s
                 for i,s in enumerate(stories,1)]
        if not valid:
            hook=make_hook(a.region,stories)
        (out/"stories.json").write_text(json.dumps({"stories":stories,"feed_errors":errors,
          "opening_hook":hook,"repair_attempted":True,"repaired_story_indices":sorted(affected)},indent=2),encoding="utf-8")
        (out/"metadata.json").write_text(json.dumps(metadata(a.region,stories,hook),indent=2),encoding="utf-8")
        rendered=render(a.region,stories,out,hook) or stories
        result=review(a.region,rendered,out)
        result["repair_attempted"]=True
        result["repaired_story_indices"]=sorted(affected)
        (out/"editorial-review.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
        if result.get("status")=="failed" or result.get("pass") is False:
            raise RuntimeError("Editorial review failed after one repair attempt; inspect review report")

if __name__=="__main__": main()
