"""Independent publisher discovery using GDELT; this is corroboration, not proof of truth."""
import json,re,urllib.parse,urllib.request

def words(s):
    return set(re.findall(r"[a-z0-9]{3,}",s.lower()))-{"the","and","for","from","with","after","before","says","what","will"}

def discover(story):
    query='"'+story["title"].replace('"',"")+'"'
    params={"query":query,"mode":"ArtList","format":"json","maxrecords":10,"sort":"HybridRel"}
    url="https://api.gdeltproject.org/api/v2/doc/doc?"+urllib.parse.urlencode(params)
    req=urllib.request.Request(url,headers={"User-Agent":"NewsStudio/1.0"})
    try:
        with urllib.request.urlopen(req,timeout=15) as response:data=json.load(response)
        matches=[]
        target=words(story["title"])
        for article in data.get("articles",[]):
            domain=(article.get("domain") or "").lower()
            title=article.get("title") or ""
            overlap=len(target&words(title))/max(1,len(target|words(title)))
            if domain and domain!=story["source"] and overlap>=.35:
                matches.append({"domain":domain,"title":title,"url":article.get("url","")})
        unique={m["domain"]:m for m in matches}
        return list(unique.values())[:5]
    except Exception as exc:
        return []

def corroborate(stories):
    for story in stories:
        discovered=discover(story)
        existing=set(story.get("corroborating_sources",[]))
        for item in discovered:existing.add(item["domain"])
        story["corroborating_sources"]=sorted(existing)
        story["corroboration_count"]=len(existing)
        story["independent_coverage"]=discovered
        story["fact_check_status"]="publisher_match_found" if len(existing)>1 else "single_source_unconfirmed"
    return stories
