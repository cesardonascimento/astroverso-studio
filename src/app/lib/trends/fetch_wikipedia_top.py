from dataclasses import dataclass
from datetime import date, timedelta

import httpx

from app.lib.trends.read_feed import USER_AGENT

API_URL = "https://wikimedia.org/api/rest_v1/metrics/pageviews/top-per-country/{country}/all-access/{day}"
SKIPPED = ("Main_Page", "Página_principal", "Pagina_principale", "Hauptseite", "Accueil")


@dataclass
class WikipediaArticle:
    title: str
    project: str
    views: int
    url: str


class FetchWikipediaTop:
    def __init__(self, timeout: float = 20.0):
        self.timeout = timeout

    def execute(self, country: str, today: date, limit: int = 25) -> tuple[str, list[WikipediaArticle]]:
        for days_back in (1, 2, 3):
            day = today - timedelta(days=days_back)
            response = httpx.get(API_URL.format(country=country, day=day.strftime("%Y/%m/%d")),
                                 headers={"User-Agent": USER_AGENT}, timeout=self.timeout)
            if response.status_code == 404:
                continue
            response.raise_for_status()
            return day.isoformat(), self.parse(response.json())[:limit]
        return "", []

    def parse(self, data: dict) -> list[WikipediaArticle]:
        articles = []
        for item in data.get("items", []):
            for article in item.get("articles", []):
                name = article.get("article", "")
                if ":" in name or name.endswith(SKIPPED):
                    continue
                project = article.get("project", "")
                articles.append(WikipediaArticle(title=name.replace("_", " "), project=project,
                                                 views=int(article.get("views_ceil", article.get("views", 0))),
                                                 url=f"https://{project}.org/wiki/{name}"))
        return articles
