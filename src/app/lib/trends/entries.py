from dataclasses import dataclass, field


@dataclass
class NewsLink:
    title: str
    url: str
    source: str


@dataclass
class SearchTrend:
    title: str
    traffic: str
    published: str
    news: list[NewsLink] = field(default_factory=list)


@dataclass
class Headline:
    title: str
    url: str
    source: str
    published: str
