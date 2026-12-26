"""YouTube Analytics feedback loop for future hook experiments."""
import datetime,json,os,sys,re
from pathlib import Path
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

def hook_style(description):
    m=re.search(r"OPENING_HOOK:\s*(.+)",description or "",re.I)
    hook=m.group(1).strip() if m else ""
    if "?" in hook:return "question"
    if re.search(r"\b\d+\b",hook):return "number"
    if hook.lower().startswith(("here is","here's","first,")):return "direct"
    return "specific" if hook else "unknown"

def topic_bucket(title):
    text=(title or "").lower()
    groups={"policy":("government","court","election","minister","parliament","policy"),
      "economy":("economy","bank","trade","budget","market","business"),
      "science":("science","space","technology","research"),
      "health":("health","hospital","medical","disease"),
      "weather":("weather","storm","flood","climate","earthquake"),
      "sports":("cricket","football","sport","championship")}
    return next((name for name,terms in groups.items() if any(t in text for t in terms)),"other")

def main():
    region=sys.argv[1] if len(sys.argv)>1 else "news"
    folder=Path("output")/region;folder.mkdir(parents=True,exist_ok=True)
    memory_path=folder/"strategy-memory.json"
    required=["YOUTUBE_CLIENT_ID","YOUTUBE_CLIENT_SECRET","YOUTUBE_REFRESH_TOKEN"]
    missing=[x for x in required if not os.getenv(x)]
    if missing:
        memory_path.write_text(json.dumps({"preferred_hook_style":"direct","sample_count":0,"status":"not_configured"},indent=2))
        (folder/"analytics.json").write_text(json.dumps({"status":"not_configured","missing":missing},indent=2));return
    scopes=["https://www.googleapis.com/auth/yt-analytics.readonly","https://www.googleapis.com/auth/youtube.readonly"]
    creds=Credentials(None,refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],token_uri="https://oauth2.googleapis.com/token",
      client_id=os.environ["YOUTUBE_CLIENT_ID"],client_secret=os.environ["YOUTUBE_CLIENT_SECRET"],scopes=scopes)
    analytics=build("youtubeAnalytics","v2",credentials=creds)
    youtube=build("youtube","v3",credentials=creds)
    end=datetime.date.today()-datetime.timedelta(days=2);start=end-datetime.timedelta(days=27)
    data=analytics.reports().query(ids="channel==MINE",startDate=start.isoformat(),endDate=end.isoformat(),
      metrics="views,averageViewDuration,averageViewPercentage",dimensions="video",sort="-views",maxResults=50).execute()
    rows=data.get("rows",[]);ids=[str(row[0]) for row in rows if row and row[0]];videos={}
    for i in range(0,len(ids),50):
        response=youtube.videos().list(part="snippet",id=",".join(ids[i:i+50])).execute()
        for video in response.get("items",[]):videos[video["id"]]=video["snippet"]
    styles={};details=[];topics={};durations=[]
    for row in rows:
        vid=str(row[0]);views=float(row[1] or 0);avg=float(row[3] or 0);snippet=videos.get(vid,{})
        style=hook_style(snippet.get("description",""))
        if style!="unknown":
            bucket=styles.setdefault(style,{"weighted":0.0,"views":0.0,"videos":0})
            bucket["weighted"]+=avg*max(1,views);bucket["views"]+=max(1,views);bucket["videos"]+=1
        topic=topic_bucket(snippet.get("title",""))
        bucket=topics.setdefault(topic,{"weighted":0.0,"views":0.0,"videos":0})
        bucket["weighted"]+=avg*max(1,views);bucket["views"]+=max(1,views);bucket["videos"]+=1
        durations.append(float(row[2] or 0))
        details.append({"topic":topic,"video_id":vid,"title":snippet.get("title",""),"views":views,
          "average_view_duration":row[2],"average_view_percentage":avg,"hook_style":style})
    eligible={k:v for k,v in styles.items() if v["videos"]>=2}
    preferred=max(eligible,key=lambda k:eligible[k]["weighted"]/eligible[k]["views"]) if eligible else "direct"
    memory={"status":"learned" if eligible else "collecting_data","preferred_hook_style":preferred,
      "sample_count":len(details),"style_metrics":{k:{"videos":v["videos"],"average_view_percentage":round(v["weighted"]/v["views"],2)} for k,v in styles.items()},
      "updated":datetime.datetime.now(datetime.timezone.utc).isoformat()}
    memory["topic_metrics"]={k:{"videos":v["videos"],"average_view_percentage":round(v["weighted"]/v["views"],2)} for k,v in topics.items()}
    memory["average_view_duration_seconds"]=round(sum(durations)/len(durations),2) if durations else None
    report={"status":"ok","period":{"start":start.isoformat(),"end":end.isoformat()},"videos":details,"hook_experiment_summary":memory}
    memory_path.write_text(json.dumps(memory,indent=2));(folder/"analytics.json").write_text(json.dumps(report,indent=2))
if __name__=="__main__":main()
