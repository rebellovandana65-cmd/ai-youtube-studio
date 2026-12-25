"""Licensed Wikimedia Commons image search with relevance and sharpness screening."""
import html,io,json,re,urllib.parse,urllib.request
from PIL import Image,ImageFilter,ImageStat

STOP={"the","and","for","from","with","after","before","says","will","this","that","have","over","into","their","thousands","people","today","news","what","when","where","who","dead","found","says","report"}
ALLOWED={"CC BY 4.0","CC BY-SA 4.0","CC0","Public domain","CC BY 3.0","CC BY-SA 3.0"}

def fetch(url):
    req=urllib.request.Request(url,headers={"User-Agent":"NewsStudio/1.0 (licensed editorial illustrations)"})
    with urllib.request.urlopen(req,timeout=8) as response:return response.read(12000000)

def ordered_terms(s):return list(dict.fromkeys(w for w in re.findall(r"[a-z]{4,}",s.lower()) if w not in STOP))\ndef terms(s):return set(ordered_terms(s))

def illustration(title,dest):
    ordered=ordered_terms(title);target=set(ordered)\n    if len(target)<2:return None\n    # Keep the query deterministic; prefer the first meaningful headline terms.\n    queries=["\\""+ " ".join(ordered[:4]) +"\\""," ".join(ordered[:3])]
    best=None
    try:
        for query in queries:
            params={"action":"query","generator":"search","gsrsearch":query,"gsrnamespace":6,
                    "gsrlimit":12,"prop":"imageinfo","iiprop":"url|extmetadata|size",
                    "iiurlwidth":1200,"format":"json"}
            data=json.loads(fetch("https://commons.wikimedia.org/w/api.php?"+urllib.parse.urlencode(params)))
            for page in data.get("query",{}).get("pages",{}).values():
                info=(page.get("imageinfo") or [{}])[0];meta=info.get("extmetadata",{})
                license=meta.get("LicenseShortName",{}).get("value","")
                if license not in ALLOWED:continue
                url=info.get("thumburl","")
                if not url.startswith("https://upload.wikimedia.org/") or not re.search(r"\.(jpg|jpeg|png)(\?|$)",url,re.I):continue
                if info.get("width",0)<800 or info.get("height",0)<500:continue
                name=page.get("title","").replace("File:"," ").replace("_"," ")
                desc=meta.get("ImageDescription",{}).get("value","")
                searchable=terms(name+" "+re.sub(r"<[^>]*>"," ",desc))
                relevance=len(target&searchable)/max(1,len(target))
                if relevance<.35:continue
                raw=fetch(url)
                im=Image.open(io.BytesIO(raw)).convert("RGB")
                sharpness=ImageStat.Stat(im.filter(ImageFilter.FIND_EDGES)).stddev
                if max(sharpness)<8:continue
                score=relevance+min(.2,info.get("width",0)/10000)
                if best is None or score>best[0]:best=(score,im,meta,license,info,relevance,sharpness)
            if best and best[5]>=.5:break
        if not best:return None
        _,im,meta,license,info,relevance,sharpness=best
        im.thumbnail((1600,1200));im.save(dest,"JPEG",quality=90)
        author=html.unescape(re.sub(r"<[^>]*>","",meta.get("Artist",{}).get("value","Unknown")))[:200]
        return {"license":license,"author":author,"page":info.get("descriptionurl",""),
                "relevance_score":round(relevance,3),"sharpness_score":round(max(sharpness),2),
                "label":"Illustrative image; not evidence of the event"}
    except Exception as exc:
        print("Commons image lookup unavailable:",type(exc).__name__)
    return None
