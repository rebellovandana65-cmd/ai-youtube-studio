import datetime as dt
from newsroom import parse_feed, rank, script, metadata

def test_feed_freshness_and_attribution():
    xml=b"""<rss><channel><item><title>India launches new research project</title><link>https://example.org/story</link><description>Researchers announced the project.</description><pubDate>Fri, 25 Dec 2026 12:00:00 GMT</pubDate></item></channel></rss>"""
    now=dt.datetime(2026,12,25,14,tzinfo=dt.timezone.utc)
    stories=parse_feed(xml,now)
    assert len(stories)==1 and stories[0]["source"]=="example.org"
    assert not parse_feed(xml,now+dt.timedelta(days=3))
    assert "example.org" in script(stories)[0]["narration"]
    assert stories[0]["url"] in metadata("india",stories)["description"]

def test_rank_deduplicates():
    item=dict(title="India launches new research project",url="https://example.org/a",age_hours=1,description="")
    assert len(rank([item,item]))==1
