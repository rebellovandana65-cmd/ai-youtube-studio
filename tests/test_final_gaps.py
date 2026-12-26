import json
import sys
import pytest
import newsroom
import news_render
import news_review
import script_agent


def test_numeric_guard_falls_back(monkeypatch):
    story={"title":"Agency announces 12 projects","description":"The agency announced 12 projects.","source":"example.org"}
    monkeypatch.setenv("GEMINI_API_KEY","test")
    class Response:
        def __enter__(self): return self
        def __exit__(self,*args): pass
        def read(self):
            return json.dumps({"candidates":[{"content":{"parts":[{"text":json.dumps({
                "narrations":["The agency announced 99 projects."],
                "hook_options":["A new update","The latest update"],
                "selected_hook":"A new update"})}]}}]}).encode()
    monkeypatch.setattr(script_agent.urllib.request,"urlopen",lambda *a,**k:Response())
    narrations,hook,engine=script_agent.generate("india",[story])
    assert engine=="extractive_fallback"
    assert "99" not in narrations[0]


def test_editorial_repair_targets_only_reported_story(tmp_path,monkeypatch):
    stories=[dict(title=f"Agency announces research project {i}",description="A new project was announced.",
      source="example.org",url=f"https://example.org/{i}",corroboration_count=1) for i in (1,2)]
    monkeypatch.setattr(newsroom,"research",lambda region:(stories,[]))
    monkeypatch.setattr(script_agent,"generate",lambda *args:(["First narration","Second narration"],"Opening","test"))
    calls=[]
    def render(region,items,out,hook):
        calls.append(items)
        return items
    monkeypatch.setattr(news_render,"render",render)
    reviews=iter([{"status":"reviewed","pass":False,"story_indices":[2]},
                  {"status":"reviewed","pass":True}])
    monkeypatch.setattr(news_review,"review",lambda *args:next(reviews))
    monkeypatch.setattr(sys,"argv",["newsroom.py","--region","india","--output",str(tmp_path)])
    newsroom.main()
    assert len(calls)==2
    assert calls[1][0]["narration"]=="First narration"
    assert calls[1][1]["repair_vector"] is True
    assert "According to" in calls[1][1]["narration"]
    report=json.loads((tmp_path/"india"/"editorial-review.json").read_text())
    assert report["repaired_story_indices"]==[2]
