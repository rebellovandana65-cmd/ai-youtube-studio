import datetime as dt
from newsroom import parse_feed,rank,script,metadata,make_hook

def test_feed_freshness_and_attribution():
    xml=b"""<rss><channel><item><title>India launches new research project</title><link>https://example.org/story</link><description>Researchers announced the project.</description><pubDate>Fri, 25 Dec 2026 12:00:00 GMT</pubDate></item></channel></rss>"""
    now=dt.datetime(2026,12,25,14,tzinfo=dt.timezone.utc)
    stories=parse_feed(xml,now)
    assert len(stories)==1 and stories[0]["source"]=="example.org"
    assert not parse_feed(xml,now+dt.timedelta(days=3))
    assert "example.org" in script(stories)[0]["narration"]
    assert stories[0]["url"] in metadata("india",script(stories),make_hook("india",script(stories)))["description"]

def test_rank_deduplicates_and_corroborates():
    a=dict(title="India launches new research project",url="https://example.org/a",age_hours=1,description="A detailed summary.",source="example.org")
    b=dict(title="India launches new research project today",url="https://example.net/b",age_hours=2,description="Other publisher summary.",source="example.net")
    ranked=rank([a,b,a])
    assert len(ranked)==1 and ranked[0]["corroboration_count"]==2
    assert ranked[0]["score"]>0

def test_old_and_future_items_are_rejected():
    base=dt.datetime(2026,12,25,14,tzinfo=dt.timezone.utc)
    def feed(date):
        return f"<rss><channel><item><title>New national science research project</title><link>https://example.org/story</link><description>Research summary text.</description><pubDate>{date}</pubDate></item></channel></rss>".encode()
    assert parse_feed(feed("Mon, 21 Dec 2026 12:00:00 GMT"),base)==[]
    assert parse_feed(feed("Sat, 26 Dec 2026 12:00:00 GMT"),base)==[]

def test_hook_not_misleading():
    story=dict(title="Central bank announces policy decision",source="example.org",description="Summary",url="https://example.org/a",corroboration_count=1,corroborating_sources=["example.org"])
    hook=make_hook("india",[story])
    assert "shocking" not in hook.lower()
    assert "breaking" not in hook.lower()

def test_google_news_publisher_domain_is_preserved():
    xml=b"""<rss><channel><item><title>India announces new climate programme</title><link>https://news.google.com/rss/articles/example</link><source url="https://www.reuters.com/world/india/">Reuters</source><description>Publisher summary.</description><pubDate>Fri, 25 Dec 2026 12:00:00 GMT</pubDate></item></channel></rss>"""
    now=dt.datetime(2026,12,25,14,tzinfo=dt.timezone.utc)
    item=parse_feed(xml,now)[0]
    assert item["source"]=="www.reuters.com"
    assert item["source_name"]=="Reuters"

def test_story_warnings_flag_single_source():
    from newsroom import story_warnings
    warnings=story_warnings([{"source":"example.org","corroboration_count":1,"description":"A summary"}])
    assert any("lacks independent claim corroboration" in x for x in warnings)
    assert any("distinct publisher" in x for x in warnings)

def test_metadata_has_source_and_short_title():
    stories=[dict(title="A policy decision",url="https://example.org/story",source="example.org")]
    result=metadata("global",stories,"A short hook")
    assert result["title"] and len(result["title"])<=100
    assert "https://example.org/story" in result["description"]

def test_numeric_claims_are_detected_for_fact_check():
    from factcheck import numeric_claims
    assert numeric_claims("The rate rose 12.5% in 2026") == {"12.5%", "2026"}

def test_main_writes_story_quality_report(tmp_path,monkeypatch):
    import json,sys,newsroom,script_agent,news_render,news_review
    story={"title":"National science agency announces new research programme",
      "url":"https://example.org/story","source":"example.org","source_name":"Example News",
      "description":"The agency announced a new research programme today.",
      "age_hours":1,"corroboration_count":1,"fact_check_status":"needs_human_review"}
    monkeypatch.setattr(newsroom,"research",lambda region:([story],[]))
    monkeypatch.setattr(script_agent,"generate",lambda *args:(["According to Example News, a new research programme was announced."],"Here is the key update.","test-fallback"))
    monkeypatch.setattr(news_render,"render",lambda *args:None)
    monkeypatch.setattr(news_review,"review",lambda *args:{"status":"not_run","pass":None})
    monkeypatch.setattr(sys,"argv",["newsroom.py","--region","india","--output",str(tmp_path)])
    newsroom.main()
    report=json.loads((tmp_path/"india"/"story-quality.json").read_text())
    assert report["stories_selected"]==1
    assert any("human verification" in warning for warning in report["warnings"])

def test_thumbnail_and_caption_chunks_are_mobile_safe(tmp_path):
    from PIL import Image
    from news_render import make_thumbnail,caption_chunks
    story={"title":"National science agency announces a major new research programme",
      "source":"example.org","source_name":"Example News"}
    target=tmp_path/"thumbnail.png"
    make_thumbnail("india",story,target)
    with Image.open(target) as im:
        assert im.size==(1280,720)
    chunks=caption_chunks("This is a long sentence designed to become several short mobile subtitle lines without excessive width.")
    assert chunks and all(len(chunk)<=36 and len(chunk.split())<=7 for chunk in chunks)

def test_rank_limits_source_dominance_when_alternatives_exist():
    from newsroom import rank
    titles=["Solar mission reaches orbit after launch","National court issues landmark education ruling",
      "Heavy rainfall warning issued across coastal districts","Central bank announces revised interest policy",
      "New wildlife corridor approved in northern region","International summit opens on climate finance",
      "Technology firm launches new data centre","Local football club reaches championship final"]
    items=[]
    for i,title in enumerate(titles):
        source="a.example" if i<5 else "b.example"
        items.append({"title":title,"url":f"https://{source}/{i}","age_hours":i+1,
          "description":"A detailed publisher summary for this separate report.","source":source})
    selected=rank(items,limit=8)
    counts={}
    for item in selected:counts[item["source"]]=counts.get(item["source"],0)+1
    assert len(selected)==6
    assert counts["a.example"]<=3
    assert counts["b.example"]<=3

def test_single_publisher_can_fill_up_to_limit():
    from newsroom import rank
    titles=["Solar mission reaches orbit after launch","National court issues landmark education ruling",
      "Heavy rainfall warning issued across coastal districts","Central bank announces revised interest policy",
      "New wildlife corridor approved in northern region"]
    items=[{"title":title,"url":f"https://a.example/{i}","age_hours":i+1,
      "description":"A detailed summary.","source":"a.example"} for i,title in enumerate(titles)]
    assert len(rank(items,limit=5))==5

def test_ass_uses_vertical_resolution(tmp_path):
    from news_render import write_ass
    path=tmp_path/"captions.ass"
    write_ass(["1\\n00:00:01,000 --> 00:00:02,000\\nA short caption".replace("\\\\n","\\n")],path)
    content=path.read_text()
    assert "PlayResX: 1080" in content and "PlayResY: 1920" in content
    assert "Dialogue: 0,0:00:01.00,0:00:02.00" in content
