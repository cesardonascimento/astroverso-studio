import xml.etree.ElementTree as ElementTree
from dataclasses import asdict, dataclass, field

import httpx

from app.dependencies import news_headlines, search_trends
from app.lib.trends import Headline, SearchTrend

TRENDS_PAGE = "https://trends.google.com/trending?geo={country}"
MAX_TRENDS = 25
MAX_HEADLINES = 20


@dataclass
class TrendSignals:
    trends: list[SearchTrend] = field(default_factory=list)
    headlines: list[Headline] = field(default_factory=list)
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
        return "\n".join(lines)

    def as_record(self) -> dict:
        return {"trends": [asdict(trend) for trend in self.trends],
                "headlines": [asdict(headline) for headline in self.headlines], "errors": self.errors}


class CollectTrendSignals:
    def execute(self, country: str) -> TrendSignals:
        signals = TrendSignals()
        try:
            signals.trends = search_trends().execute(country)[:MAX_TRENDS]
        except (httpx.HTTPError, ElementTree.ParseError) as error:
            signals.errors.append(f"Google Trends: {error}")
        try:
            signals.headlines = news_headlines().execute(country)[:MAX_HEADLINES]
        except (httpx.HTTPError, ElementTree.ParseError) as error:
            signals.errors.append(f"Google Notícias: {error}")
        return signals
