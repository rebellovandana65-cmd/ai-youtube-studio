"""Cross-publisher corroboration checks; this is evidence matching, not proof of truth."""
import html,json,re,urllib.parse,urllib.request
from html.parser import HTMLParser
TRUSTED={"reuters.com","apnews.com","bbc.com","bbc.co.uk","theguardian.com","nytimes.com",
 "aljazeera.com","dw.com","abc.net.au","indianexpress.com","thehindu.com","ndtv.com",
 "cnbc.com","bloomberg.com","npr.org","pbs.org","france24.com","scmp.com"}

def words(s):
    return set(re.findall(r"[a-z0-9]{3,}",(s or "").lower()))-{"the","and","for","from","with","after","before","says","what","will","that","this","have","into","over"}

def numeric_claims(s):
    return set(re.findall(r"(?<![a-z])\d+(?:[.,]\d+)?%?(?![a-z])",(s or "").lower()))

class Meta(HTMLParser):
    def __init__(self):
        super().__init__();self.description="";self.published=""
    def handle_starttag(self,tag,attrs):
        if tag.lower()!="meta":return
        a={k.lower():v for k,v in attrs};key=(a.get("property") or a.get("name") or "").lower()
        if key in ("description","og:description","twitter:description"):self.description=a.get("content","")
        if key in ("article:published_time","datepublished","pubdate"):self.published=a.get("content","")

def domain_ok(domain):
    return any(domain==d or domain.endswith("."+d) for d in TRUSTED)

def page_evidence(url):
    try:
        req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 (compatible; NewsStudio/1.0)"})
        with urllib.request.urlopen(req,timeout=6) as response:
            if not response.geturl().startswith("https://"):return {}
            raw=response.read(900000).decode("utf-8","replace")
        p=Meta();p.feed(raw)
        return {"summary":html.unescape(re.sub(r"<[^>]+>"," ",p.description))[:600],"published":p.published}
    except Exception:return {}

def discover(story):
    params={"query":'"'+story["title"].replace('"',"")+'"',"mode":"ArtList","format":"json","maxrecords":15,"sort":"HybridRel"}
    url="https://api.gdeltproject.org/api/v2/doc/doc?"+urllib.parse.urlencode(params)
    try:
        req=urllib.request.Request(url,headers={"User-Agent":"NewsStudio/1.0"})
        with urllib.request.urlopen(req,timeout=8) as response:data=json.load(response)
    except Exception:return []
    original=words(story["title"]);nums=numeric_claims(story["title"]+" "+story.get("description",""))
    matches=[]
    for article in data.get("articles",[]):
        domain=(article.get("domain") or "").lower();title=article.get("title") or "";link=article.get("url") or ""
        if not domain_ok(domain) or domain.removeprefix("www.")==story["source"].removeprefix("www.") or not link.startswith("https://"):continue
        overlap=len(original&words(title))/max(1,len(original|words(title)))
        if overlap<.38:continue
        evidence=page_evidence(link);summary=evidence.get("summary","")
        combined=title+" "+summary
        candidate_nums=numeric_claims(combined)
        numeric_match=not nums or nums.issubset(candidate_nums)
        # A headline match alone is not enough when the original report contains figures.
        if not numeric_match:continue
        matches.append({"domain":domain,"title":title,"url":link,"summary":summary,
          "published":evidence.get("published",""),"title_overlap":round(overlap,3),
          "numeric_claims_match":numeric_match})
    unique={}
    for item in matches:unique.setdefault(item["domain"],item)
    return list(unique.values())[:5]

def corroborate(stories):
    for story in stories:
        discovered=discover(story)
        original=set(story.get("corroborating_sources",[]))
        verified={x["domain"] for x in discovered}
        story["independent_coverage"]=discovered
        story["corroborating_sources"]=sorted(original|verified)
        story["corroboration_count"]=len(original|verified)
        story["fact_check_status"]="cross_publisher_match" if verified else "needs_human_review"
        story["fact_check_note"]=("Independent publisher headline and available numeric details matched; this is not proof of truth."
          if verified else "No sufficiently matched independent publisher found. Verify claims against the original article.")
    return stories
