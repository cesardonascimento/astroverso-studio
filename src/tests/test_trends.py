import xml.etree.ElementTree as ElementTree

from app.lib.trends import FetchNewsHeadlines, FetchSearchTrends

TRENDS = """<?xml version="1.0" encoding="UTF-8"?>
<rss xmlns:ht="https://trends.google.com/trending/rss" version="2.0"><channel>
<item><title>gta 6</title><ht:approx_traffic>500+</ht:approx_traffic><pubDate>Mon, 30 Nov 2026 09:00:00</pubDate>
<ht:news_item><ht:news_item_title>GTA 6 ganha data</ht:news_item_title>
<ht:news_item_url>https://example.com/gta</ht:news_item_url><ht:news_item_source>Jornal</ht:news_item_source>
</ht:news_item></item>
<item><title>selic</title><ht:approx_traffic>200+</ht:approx_traffic></item>
</channel></rss>"""
NEWS = """<rss version="2.0"><channel><item><title>Copom mantém Selic - G1</title>
<link>https://example.com/selic</link><source url="https://g1.globo.com">G1</source><pubDate>Mon</pubDate></item>
</channel></rss>"""


class FakeFeed:
    def __init__(self, text):
        self.text = text
        self.urls = []

    def execute(self, url, timeout=20.0):
        self.urls.append(url)
        return ElementTree.fromstring(self.text)


def test_search_trends_bring_traffic_and_news():
    feed = FakeFeed(TRENDS)
    trends = FetchSearchTrends(feed).execute("BR")
    assert feed.urls == ["https://trends.google.com/trending/rss?geo=BR"]
    assert [(trend.title, trend.traffic) for trend in trends] == [("gta 6", "500+"), ("selic", "200+")]
    assert trends[0].news[0].url == "https://example.com/gta" and trends[1].news == []


def test_news_headlines_use_the_country_edition():
    feed = FakeFeed(NEWS)
    headlines = FetchNewsHeadlines(feed).execute("BR")
    assert feed.urls == ["https://news.google.com/rss?hl=pt-BR&gl=BR&ceid=BR:pt-419"]
    assert headlines[0].title == "Copom mantém Selic - G1" and headlines[0].source == "G1"
    assert FetchNewsHeadlines(feed).execute("AQ") == []
