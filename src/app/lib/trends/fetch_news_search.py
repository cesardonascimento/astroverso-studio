from urllib.parse import quote_plus

from app.lib.trends.entries import Headline
from app.lib.trends.fetch_news_headlines import EDITIONS, FetchNewsHeadlines
from app.lib.trends.read_feed import ReadFeed

SEARCH_URL = "https://news.google.com/rss/search?q={query}&hl={language}&gl={country}&ceid={country}:{edition}"


class FetchNewsSearch:
    def __init__(self, read_feed: ReadFeed | None = None):
        self.read_feed = read_feed or ReadFeed()

    def execute(self, query: str, country: str, days: int = 30) -> list[Headline]:
        if country not in EDITIONS or not query.strip():
            return []
        language, edition = EDITIONS[country]
        url = SEARCH_URL.format(query=quote_plus(f"{query.strip()} when:{days}d"), language=language,
                                country=country, edition=edition)
        return FetchNewsHeadlines(self.read_feed).parse(self.read_feed.execute(url))
