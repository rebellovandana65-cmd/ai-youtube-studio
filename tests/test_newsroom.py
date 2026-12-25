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

def test_hook_not_clickbait():
    story=dict(title="Central bank announces policy decision",source="example.org",description="Summary",url="https://example.org/a",corroboration_count=1,corroborating_sources=["example.org"])
    from newsroom import make_hook
    hook=make_hook("india",[story])
    assert "shocking" not in hook.lower()
