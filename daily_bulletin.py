"""Build review-only daily news scripts from attributed RSS headlines."""
import argparse
import json
from pathlib import Path
from news_intake import collect, shortlist

def build_bulletin(category, stories, errors):
    selected=shortlist(stories)
    if not selected:
        raise ValueError(f"No fresh stories for {category}; feed errors: {errors}")
    segments=[]
    for i, item in enumerate(selected,1):
        source=item["sources"][0]
        # Headlines are attributed, not rewritten into unverified claims.
        narration=f"Story {i}. {source['publisher']} reports: {item['headline']}."
        segments.append({**item,"narration":narration,"visual_brief":"Use a licensed relevant visual or original text card; verify before publication."})
    return {"category":category,"status":"editorial-review-required",
            "format":{"width":1080,"height":1920,"max_seconds":180},
            "segments":segments,"feed_errors":errors,
            "limitations":["Headline matching is not fact verification.",
            "No article body or independent claim verification; do not publish without review.",
            "No rendered video or licensed assets in this package."]}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--output",default="output")
    args=p.parse_args()
    out=Path(args.output)
    out.mkdir(parents=True,exist_ok=True)
    failed=False
    for category in ("india","global"):
        stories,errors=collect(category)
        try:
            result=build_bulletin(category,stories,errors)
            (out/f"{category}-bulletin.json").write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding="utf-8")
            print(f"{category}: {len(result['segments'])} reviewable headlines")
        except ValueError as exc:
            print(exc)
            failed=True
    if failed: raise SystemExit(1)

if __name__=="__main__": main()
