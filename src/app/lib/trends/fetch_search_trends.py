import xml.etree.ElementTree as ElementTree

from app.lib.trends.entries import NewsLink, SearchTrend
from app.lib.trends.read_feed import ReadFeed

NAMESPACE = {"ht": "https://trends.google.com/trending/rss"}
FEED_URL = "https://trends.google.com/trending/rss?geo={country}"


class FetchSearchTrends:
    def __init__(self, read_feed: ReadFeed | None = None):
        self.read_feed = read_feed or ReadFeed()

    def execute(self, country: str) -> list[SearchTrend]:
        return self.parse(self.read_feed.execute(FEED_URL.format(country=country)))

    def parse(self, root: ElementTree.Element) -> list[SearchTrend]:
        trends = []
        for item in root.iter("item"):
            news = [NewsLink(title=self._text(news, "ht:news_item_title"), url=self._text(news, "ht:news_item_url"),
                             source=self._text(news, "ht:news_item_source"))
                    for news in item.findall("ht:news_item", NAMESPACE)]
            trends.append(SearchTrend(title=self._text(item, "title"), traffic=self._text(item, "ht:approx_traffic"),
                                      published=self._text(item, "pubDate"), news=news))
        return trends

    def _text(self, node: ElementTree.Element, path: str) -> str:
        return (node.findtext(path, default="", namespaces=NAMESPACE) or "").strip()
