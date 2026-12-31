from datetime import datetime, timezone
import pytest
from news_intake import parse_feed, shortlist, Story
from daily_bulletin import build_bulletin

def test_freshness_and_invalid_dates():
    xml=b"""<rss><channel>
    <item><title>India budget talks begin</title><link>https://example.com/a</link><pubDate>Thu, 31 Dec 2026 08:00:00 GMT</pubDate></item>
    <item><title>Old</title><link>https://example.com/b</link><pubDate>Mon, 01 Jan 2024 00:00:00 GMT</pubDate></item>
    <item><title>Bad</title><link>https://example.com/c</link><pubDate>invalid</pubDate></item>
    </channel></rss>"""
    result=parse_feed(xml,"india",datetime(2026,12,31,10,tzinfo=timezone.utc))
    assert len(result)==1 and result[0].category=="india"

def test_corroboration_is_not_verification():
    a=Story("India budget talks begin today","https://a.test/1","a.test","2026-12-31","india")
    b=Story("India budget talks begin today","https://b.test/2","b.test","2026-12-31","india")
    items=shortlist([a,a,b])
    assert len(items)==1 and len(items[0]["sources"])==2
    assert items[0]["review_required"]
    assert items[0]["corroboration"]=="headline-match-only"

def test_bulletin_review_and_format():
    a=Story("India budget talks begin today","https://a.test/1","a.test","2026-12-31","india")
    out=build_bulletin("india",[a],[])
    assert out["format"]["width"]==1080 and out["format"]["height"]==1920
    assert out["status"]=="editorial-review-required"
    assert out["segments"][0]["sources"][0]["url"]=="https://a.test/1"
    with pytest.raises(ValueError): build_bulletin("global",[],[])
