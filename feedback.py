"""Bounded observational feedback; editorial importance remains primary."""
import json
from pathlib import Path

def topic_bucket(title):
    text=(title or "").lower()
    groups={"policy":("government","court","election","minister","parliament","policy"),
      "economy":("economy","bank","trade","budget","market","business"),
      "science":("science","space","technology","research"),
      "health":("health","hospital","medical","disease"),
      "weather":("weather","storm","flood","climate","earthquake"),
      "sports":("cricket","football","sport","championship")}
    return next((name for name,terms in groups.items() if any(t in text for t in terms)),"other")

def apply_feedback(stories,path):
    try: memory=json.loads(Path(path).read_text())
    except (OSError,ValueError,TypeError): return stories
    metrics=memory.get("topic_metrics",{})
    def score(s):
        bucket=metrics.get(topic_bucket(s.get("title","")),{})
        # At least three videos; cap adjustment at two ranking points.
        boost=0
        if bucket.get("videos",0)>=3:
            boost=max(-2,min(2,(float(bucket.get("average_view_percentage",50))-50)/25))
        return s.get("score",0)+boost
    return sorted(stories,key=score,reverse=True)
