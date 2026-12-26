"""Optional source-grounded AI scriptwriter and hook evaluator."""
import json,os,urllib.request
from pathlib import Path

def generate(region,stories,memory_path=None):
    key=os.getenv("GEMINI_API_KEY","").strip()
    fallback=[]
    for s in stories:
        body=s.get("description") or "The publisher feed contains a headline but no further summary."
        fallback.append("According to "+s["source"].removeprefix("www.")+", "+s["title"]+". "+body+
          (" This is also listed by "+", ".join(s.get("corroborating_sources",[]))+"." if s.get("corroboration_count",1)>1 else " This remains a single-source report."))
    memory={}
    if memory_path and Path(memory_path).exists():
        try: memory=json.loads(Path(memory_path).read_text())
        except Exception: memory={}
    preferred=memory.get("preferred_hook_style","direct")
    templates={"direct":f"Here is what matters in {region.title()} news today.","question":f"What changed in {region.title()} today? Here are the key headlines.","number":f"{len(stories)} {region.title()} headlines you need to know today.","specific":"First, the headline: "+stories[0]["title"]+"."}
    default_hook=templates.get(preferred,templates["direct"])
    if not key:return fallback,default_hook,"extractive_fallback"
    model=os.getenv("GEMINI_MODEL") or "gemini-3.8-flash"
    prompt=("Write a concise, engaging but non-sensational news Shorts script. Return JSON exactly with "
      "narrations (array with one string per input story, 25-42 words each), hook_options (3 strings), "
      "selected_hook (one of those strings). Use only facts explicitly present in the supplied title/summary. "
      "Do not add causes, consequences, statistics, quotes, context or predictions absent from source text. "
      "When a summary is missing, say the publisher has not provided more detail in the feed. Keep attribution "
      "clear. Never use misleading clickbait. Rank hooks for clarity and specificity, not claimed virality. Past retention preference: " + preferred + ". "
      "Region: "+region+"; source data: "+json.dumps(stories))
    body=json.dumps({"contents":[{"parts":[{"text":prompt}]}],
      "generationConfig":{"responseMimeType":"application/json","temperature":0.35}}).encode()
    req=urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
      data=body,headers={"Content-Type":"application/json","x-goog-api-key":key},method="POST")
    try:
        with urllib.request.urlopen(req,timeout=90) as response:data=json.load(response)
        result=json.loads(data["candidates"][0]["content"]["parts"][0]["text"])
        narrations=result["narrations"];hooks=result["hook_options"];hook=result["selected_hook"]
        if len(narrations)!=len(stories) or len(hooks)<2 or hook not in hooks:raise ValueError("Invalid script response shape")
        if any(not isinstance(x,str) or not x.strip() or len(x.split())>55 for x in narrations):raise ValueError("Narration length/shape invalid")
        # Reject invented numeric claims, including dates and percentages.
        # This is a conservative guard, not a substitute for editorial verification.
        from factcheck import numeric_claims
        for narration,story in zip(narrations,stories):
            allowed=numeric_claims(story["title"]+" "+story.get("description",""))
            if not numeric_claims(narration).issubset(allowed):
                raise ValueError("Narration contains unsupported numeric claims")
        allowed_hook=numeric_claims(stories[0]["title"]+" "+stories[0].get("description",""))
        if not numeric_claims(hook).issubset(allowed_hook):
            raise ValueError("Hook contains unsupported numeric claims")
        return narrations,hook,"gemini_source_grounded"
    except Exception as exc:
        print("AI scriptwriter unavailable; using source-extractive fallback:",type(exc).__name__)
        return fallback,default_hook,"extractive_fallback"
