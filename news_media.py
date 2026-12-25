"""Optional licensed Commons illustrations."""
import html, json, re, urllib.parse, urllib.request, io
from PIL import Image

def fetch(url):
    req=urllib.request.Request(url,headers={"User-Agent":"NewsStudio/1.0 (news illustration)"})
    with urllib.request.urlopen(req,timeout=20) as response:
        return response.read(12000000)

def illustration(title,dest):
    stop={"the","and","for","from","with","after","before","says","will","this","that","have","over","into","their","thousands","people","today","news","what","when","where","who"}
    words=[w for w in re.findall(r"[A-Za-z]{4,}",title.lower()) if w not in stop]
    if not words:return None
    queries=[" ".join(words[:3])," ".join(words[1:4])," ".join(words[:2])]
    try:
      for query in queries:
        params={"action":"query","generator":"search","gsrsearch":query,
                "gsrnamespace":6,"gsrlimit":12,"prop":"imageinfo",
                "iiprop":"url|extmetadata|size","iiurlwidth":1200,"format":"json"}
        data=json.loads(fetch("https://commons.wikimedia.org/w/api.php?"+urllib.parse.urlencode(params)))
        for page in data.get("query",{}).get("pages",{}).values():
            info=(page.get("imageinfo") or [{}])[0]
            meta=info.get("extmetadata",{})
            license=meta.get("LicenseShortName",{}).get("value","")
            if license not in ("CC BY 4.0","CC BY-SA 4.0","CC0","Public domain","CC BY 3.0","CC BY-SA 3.0"): continue
            url=info.get("thumburl","")
            if not url.startswith("https://upload.wikimedia.org/") or not re.search(r"\.(jpg|jpeg|png)(\?|$)",url,re.I): continue
            if info.get("width",0)<800 or info.get("height",0)<500: continue
            image=Image.open(io.BytesIO(fetch(url))).convert("RGB")
            image.save(dest,"JPEG",quality=90)
            author=html.unescape(re.sub(r"<[^>]*>","",meta.get("Artist",{}).get("value","Unknown")))[:200]
            return {"license":license,"author":author,"page":info.get("descriptionurl","")}
    except Exception as exc:
        print("Illustration unavailable:",type(exc).__name__)
    return None
