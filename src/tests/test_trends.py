import xml.etree.ElementTree as ElementTree
from datetime import date

import httpx

from app.lib.trends import FetchNewsHeadlines, FetchSearchTrends, FetchWikipediaTop
from app.lib.youtube import FetchPopularVideos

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


class FakeResponse:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self.payload = payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("erro", request=None, response=None)

    def json(self):
        return self.payload


def test_wikipedia_top_skips_service_pages_and_missing_days(monkeypatch):
    articles = [{"article": "Wikipédia:Página_principal", "project": "pt.wikipedia", "views_ceil": 47400},
                {"article": "Main_Page", "project": "en.wikipedia", "views_ceil": 33600},
                {"article": "Copa_Libertadores_da_América", "project": "pt.wikipedia", "views_ceil": 20800}]
    calls = []

    def fake_get(url, **kwargs):
        calls.append(url)
        if url.endswith("2026/11/29"):
            return FakeResponse(404, {})
        return FakeResponse(200, {"items": [{"articles": articles}]})

    monkeypatch.setattr("app.lib.trends.fetch_wikipedia_top.httpx.get", fake_get)
    day, found = FetchWikipediaTop().execute("BR", date(2026, 11, 30))
    assert day == "2026-11-28" and len(calls) == 2 and "top-per-country/BR/" in calls[0]
    assert [(article.title, article.views) for article in found] == [("Copa Libertadores da América", 20800)]


def test_popular_videos_bring_statistics_and_category_names(monkeypatch):
    def fake_get(url, params, timeout):
        assert params["key"] == "chave" and params["regionCode"] == "BR"
        if url.endswith("videoCategories"):
            return FakeResponse(200, {"items": [{"id": "10", "snippet": {"title": "Música"}}]})
        return FakeResponse(200, {"items": [{"id": "abc", "snippet": {"title": "Clipe", "channelTitle": "Canal",
                                                                       "categoryId": "10", "tags": ["a"]},
                                             "statistics": {"viewCount": "1500", "likeCount": "30"}}]})

    monkeypatch.setattr("app.lib.youtube.fetch_popular_videos.httpx.get", fake_get)
    video = FetchPopularVideos("chave").execute("BR")[0]
    assert (video.title, video.category, video.views, video.likes, video.comments) == ("Clipe", "Música", 1500, 30, 0)
    assert video.url == "https://www.youtube.com/watch?v=abc"
