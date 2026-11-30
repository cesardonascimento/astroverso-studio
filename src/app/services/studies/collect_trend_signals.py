import xml.etree.ElementTree as ElementTree
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime

import httpx

from app.dependencies import news_headlines, popular_videos, search_trends, wikipedia_top
from app.lib.trends import EDITIONS, Headline, SearchTrend, WikipediaArticle
from app.lib.youtube import PopularVideo

TRENDS_PAGE = "https://trends.google.com/trending?geo={country}"
YOUTUBE_PAGE = "https://www.youtube.com/feed/trending?gl={country}"
MAX_TRENDS = 25
MAX_HEADLINES = 20
FEED_ERRORS = (httpx.HTTPError, ElementTree.ParseError, ValueError, KeyError)


@dataclass
class TrendSignals:
    trends: list[SearchTrend] = field(default_factory=list)
    headlines: list[Headline] = field(default_factory=list)
    wikipedia_day: str = ""
    wikipedia: list[WikipediaArticle] = field(default_factory=list)
    youtube: list[PopularVideo] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def as_text(self) -> str:
        lines = ["Buscas em alta no Google do país agora (Google Trends, com o volume aproximado de buscas):"]
        for trend in self.trends:
            news = "; ".join(f"{item.title} ({item.source}, {item.url})" for item in trend.news[:2])
            lines.append(f"- {trend.title} · {trend.traffic or '?'} buscas · {trend.published}"
                         + (f" · notícias: {news}" if news else ""))
        if not self.trends:
            lines.append("- indisponível")
        lines.append("Manchetes principais do país agora (Google Notícias):")
        lines += [f"- {headline.title} ({headline.url})" for headline in self.headlines] or ["- indisponível"]
        lines.append(f"Artigos mais lidos da Wikipedia no país em {self.wikipedia_day or '?'} (visualizações):")
        lines += [f"- {article.title} · {article.views} visualizações · {article.project}"
                  for article in self.wikipedia] or ["- indisponível"]
        return "\n".join(lines)

    def youtube_text(self) -> str:
        if not self.youtube:
            return ""
        lines = ["Vídeos mais populares do YouTube no país agora (YouTube Data API, dado oficial):"]
        lines += [f"- {video.title} · {video.channel} · {video.category} · {video.views} visualizações · "
                  f"{video.likes} curtidas · {video.comments} comentários · publicado em {video.published} · "
                  f"{video.url}" for video in self.youtube]
        return "\n".join(lines)

    def as_record(self) -> dict:
        return {"trends": [asdict(trend) for trend in self.trends],
                "headlines": [asdict(headline) for headline in self.headlines],
                "wikipedia_day": self.wikipedia_day, "wikipedia": [asdict(article) for article in self.wikipedia],
                "youtube": [asdict(video) for video in self.youtube], "errors": self.errors}


class CollectTrendSignals:
    def execute(self, country: str) -> TrendSignals:
        signals = TrendSignals()
        try:
            signals.trends = search_trends().execute(country)[:MAX_TRENDS]
        except FEED_ERRORS as error:
            signals.errors.append(f"Google Trends: {error}")
        try:
            signals.headlines = news_headlines().execute(country)[:MAX_HEADLINES]
        except FEED_ERRORS as error:
            signals.errors.append(f"Google Notícias: {error}")
        try:
            signals.wikipedia_day, signals.wikipedia = wikipedia_top().execute(country, datetime.now(UTC).date())
        except FEED_ERRORS as error:
            signals.errors.append(f"Wikipedia: {error}")
        youtube = popular_videos()
        if youtube is not None:
            try:
                signals.youtube = youtube.execute(country, EDITIONS.get(country, ("en", "en"))[0])
            except FEED_ERRORS as error:
                signals.errors.append(f"YouTube Data API: {error}")
        return signals
