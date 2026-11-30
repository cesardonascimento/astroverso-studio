from dataclasses import dataclass, field

import httpx

API_URL = "https://www.googleapis.com/youtube/v3"


@dataclass
class PopularVideo:
    title: str
    channel: str
    category: str
    views: int
    likes: int
    comments: int
    published: str
    url: str
    tags: list[str] = field(default_factory=list)


class FetchPopularVideos:
    def __init__(self, api_key: str, timeout: float = 20.0):
        self.api_key = api_key
        self.timeout = timeout

    def execute(self, country: str, language: str = "pt_BR", limit: int = 25) -> list[PopularVideo]:
        categories = self._categories(country, language)
        data = self._get("videos", {"part": "snippet,statistics", "chart": "mostPopular", "regionCode": country,
                                    "maxResults": limit, "hl": language})
        return [self._video(item, categories) for item in data.get("items", [])]

    def _categories(self, country: str, language: str) -> dict[str, str]:
        data = self._get("videoCategories", {"part": "snippet", "regionCode": country, "hl": language})
        return {item["id"]: item["snippet"]["title"] for item in data.get("items", [])}

    def _get(self, resource: str, params: dict) -> dict:
        response = httpx.get(f"{API_URL}/{resource}", params={**params, "key": self.api_key}, timeout=self.timeout)
        response.raise_for_status()
        return response.json()

    def _video(self, item: dict, categories: dict[str, str]) -> PopularVideo:
        snippet, statistics = item.get("snippet", {}), item.get("statistics", {})
        return PopularVideo(title=snippet.get("title", ""), channel=snippet.get("channelTitle", ""),
                            category=categories.get(snippet.get("categoryId", ""), ""),
                            views=int(statistics.get("viewCount", 0)), likes=int(statistics.get("likeCount", 0)),
                            comments=int(statistics.get("commentCount", 0)),
                            published=snippet.get("publishedAt", ""),
                            url=f"https://www.youtube.com/watch?v={item.get('id', '')}",
                            tags=snippet.get("tags", [])[:8])
