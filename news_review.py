"""Optional Gemini multimodal review of the rendered MP4."""
import json,os,time,urllib.request
from pathlib import Path

BASE="https://generativelanguage.googleapis.com"

def request(url,method="GET",headers=None,data=None,timeout=120):
    req=urllib.request.Request(url,data=data,headers=headers or {},method=method)
    with urllib.request.urlopen(req,timeout=timeout) as response:return response.read()

def review(region,stories,out):
    out=Path(out);video=out/"news.mp4";key=os.getenv("GEMINI_API_KEY","").strip()
    if not key:
        result={"status":"not_run","reason":"GEMINI_API_KEY not configured; human editorial review required",
                "pass":None,"issues":["AI visual/audio review requires a Gemini API key"]}
    else:
        try:
            size=video.stat().st_size
            start=request(f"{BASE}/upload/v1beta/files?key={key}","POST",
              {"X-Goog-Upload-Protocol":"resumable","X-Goog-Upload-Command":"start",
               "X-Goog-Upload-Header-Content-Length":str(size),
               "X-Goog-Upload-Header-Content-Type":"video/mp4","Content-Type":"application/json"},
              json.dumps({"file":{"display_name":f"{region}-news-review"}}).encode())
            # The resumable URL is returned in response headers, so use urllib's opener directly.
            req=urllib.request.Request(f"{BASE}/upload/v1beta/files?key={key}",data=json.dumps({"file":{"display_name":f"{region}-news-review"}}).encode(),
              headers={"X-Goog-Upload-Protocol":"resumable","X-Goog-Upload-Command":"start",
                       "X-Goog-Upload-Header-Content-Length":str(size),
                       "X-Goog-Upload-Header-Content-Type":"video/mp4","Content-Type":"application/json"},method="POST")
            with urllib.request.urlopen(req,timeout=60) as response:upload_url=response.headers.get("X-Goog-Upload-URL")
            if not upload_url:raise RuntimeError("Gemini upload URL missing")
            req=urllib.request.Request(upload_url,data=video.read_bytes(),
              headers={"Content-Length":str(size),"X-Goog-Upload-Offset":"0",
                       "X-Goog-Upload-Command":"upload, finalize","Content-Type":"video/mp4"},method="POST")
            with urllib.request.urlopen(req,timeout=180) as response:file=json.load(response)
            name=file["file"]["name"]
            for _ in range(30):
                state=json.loads(request(f"{BASE}/v1beta/{name}?key={key}"))
                if state.get("state")=="ACTIVE":break
                if state.get("state")=="FAILED":raise RuntimeError("Gemini video processing failed")
                time.sleep(5)
            else:raise RuntimeError("Gemini video processing timed out")
            model=os.getenv("GEMINI_MODEL") or "gemini-3.8-flash"
            prompt=("You are a strict Shorts quality editor. Review this complete video, including visuals, "
              "visual relevance, voice naturalness, pronunciation, pacing, caption readability/timing, audio mix, "
              "hook, story clarity and factual wording against this source list. You cannot independently prove facts. "
              "Return JSON only: {pass:boolean, score:0-100, issues:[string], repair_suggestions:[string]}. "
              "Fail if footage is unrelated, audio is robotic/unintelligible, captions obstruct content, or the video "
              "is mostly static title cards. Do not infer facts not present in sources. Sources: "+json.dumps(
                [{"title":s["title"],"url":s["url"],"summary":s["description"]} for s in stories]))
            payload={"contents":[{"parts":[{"text":prompt},{"file_data":{"mime_type":"video/mp4","file_uri":state["uri"]}}]}],
                     "generationConfig":{"responseMimeType":"application/json"}}
            data=json.loads(request(f"{BASE}/v1beta/models/{model}:generateContent?key={key}","POST",
                    {"Content-Type":"application/json"},json.dumps(payload).encode(),180))
            result=json.loads(data["candidates"][0]["content"]["parts"][0]["text"])
            result["status"]="reviewed"
            if not isinstance(result.get("pass"),bool):raise ValueError("Gemini returned invalid review")
        except Exception as exc:
            result={"status":"failed","pass":False,"issues":[f"Gemini review failed: {type(exc).__name__}"],
                    "repair_suggestions":["Inspect video and retry review after checking API credentials/model availability"]}
        (out/"editorial-review.json").write_text(json.dumps(result,indent=2))
    (out/"editorial-review.json").write_text(json.dumps(result,indent=2))
    return result
