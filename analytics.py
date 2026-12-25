"""Optional YouTube Analytics feedback report using owner-authorized OAuth."""
import datetime,json,os,sys
from pathlib import Path
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

def main():
    region=sys.argv[1] if len(sys.argv)>1 else "news"
    required=["YOUTUBE_CLIENT_ID","YOUTUBE_CLIENT_SECRET","YOUTUBE_REFRESH_TOKEN"]
    missing=[x for x in required if not os.getenv(x)]
    if missing:
        Path("output/"+region+"/analytics.json").write_text(json.dumps({"status":"not_configured","missing":missing},indent=2));return
    scopes=["https://www.googleapis.com/auth/yt-analytics.readonly"]
    creds=Credentials(None,refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],token_uri="https://oauth2.googleapis.com/token",
      client_id=os.environ["YOUTUBE_CLIENT_ID"],client_secret=os.environ["YOUTUBE_CLIENT_SECRET"],scopes=scopes)
    api=build("youtubeAnalytics","v2",credentials=creds)
    end=datetime.date.today()-datetime.timedelta(days=2);start=end-datetime.timedelta(days=27)
    data=api.reports().query(ids="channel==MINE",startDate=start.isoformat(),endDate=end.isoformat(),
      metrics="views,averageViewDuration,averageViewPercentage",dimensions="video",sort="-views",maxResults=50).execute()
    rows=data.get("rows",[])
    report={"status":"ok","period":{"start":start.isoformat(),"end":end.isoformat()},
      "headers":data.get("columnHeaders",[]),"rows":rows,
      "recommendations":["Compare the top-viewed videos and their average view percentage before changing the next scripts.",
       "Use retention and average view duration as feedback; do not treat views alone as proof of quality."]}
    Path("output/"+region).mkdir(parents=True,exist_ok=True);Path("output/"+region+"/analytics.json").write_text(json.dumps(report,indent=2))
if __name__=="__main__":main()
