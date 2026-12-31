"""Optional authenticated YouTube upload. Defaults to private; never silently publishes publicly."""
import json,os,sys
from pathlib import Path
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

def main():
    video=Path(sys.argv[1]);meta=json.loads(Path(sys.argv[2]).read_text())
    review_path=video.parent/"editorial-review.json"
    quality_path=video.parent/"quality-report.json"
    if not review_path.exists() or not quality_path.exists():
        raise SystemExit("Publishing blocked: missing quality or editorial review")
    review=json.loads(review_path.read_text())
    quality=json.loads(quality_path.read_text())
    if review.get("status")!="reviewed" or review.get("pass") is not True or quality.get("pass") is not True:
        raise SystemExit("Publishing blocked: video has not passed both quality and editorial review")
    required=["YOUTUBE_CLIENT_ID","YOUTUBE_CLIENT_SECRET","YOUTUBE_REFRESH_TOKEN"]
    missing=[x for x in required if not os.getenv(x)]
    if missing:raise SystemExit("YouTube publishing not configured; missing: "+", ".join(missing))
    scopes=["https://www.googleapis.com/auth/youtube.upload"]
    creds=Credentials(None,refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],
      token_uri="https://oauth2.googleapis.com/token",client_id=os.environ["YOUTUBE_CLIENT_ID"],
      client_secret=os.environ["YOUTUBE_CLIENT_SECRET"],scopes=scopes)
    youtube=build("youtube","v3",credentials=creds)
    status=os.getenv("YOUTUBE_PRIVACY_STATUS","private")
    if status not in ("private","unlisted","public"):raise ValueError("Invalid YOUTUBE_PRIVACY_STATUS")
    body={"snippet":{"title":meta["title"],"description":meta["description"],
      "tags":[x.lstrip("#") for x in meta.get("hashtags",[])]+meta.get("keywords",[]),
      "categoryId":"25","defaultLanguage":"en"},
      "status":{"privacyStatus":status,"selfDeclaredMadeForKids":False}}
    request=youtube.videos().insert(part="snippet,status",body=body,
      media_body=MediaFileUpload(str(video),mimetype="video/mp4",chunksize=8*1024*1024,resumable=True))
    response=None
    while response is None:status_part,response=request.next_chunk()
    region=sys.argv[4] if len(sys.argv)>4 else "news"
    Path("output/"+region).mkdir(parents=True,exist_ok=True)
    Path("output/"+region+"/youtube-upload.json").write_text(json.dumps({"video_id":response["id"],"privacy":status,
      "url":"https://youtu.be/"+response["id"]},indent=2))
    thumb=Path(sys.argv[3]) if len(sys.argv)>3 else None
    if thumb and thumb.exists():youtube.thumbnails().set(videoId=response["id"],media_body=MediaFileUpload(str(thumb))).execute()
    print("Uploaded:",response["id"],"privacy:",status)
if __name__=="__main__":main()
