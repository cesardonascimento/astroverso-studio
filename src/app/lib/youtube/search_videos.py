from datetime import UTC, datetime, timedelta

import httpx

from app.lib.youtube.fetch_popular_videos import API_URL, PopularVideo


class SearchVideos:
    def __init__(self, api_key: str, timeout: float = 20.0):
        self.api_key = api_key
        self.timeout = timeout

    def execute(self, query: str, country: str, language: str = "pt", days: int = 90,
                limit: int = 15) -> list[PopularVideo]:
        published_after = (datetime.now(UTC) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
        found = self._get("search", {"part": "snippet", "q": query, "type": "video", "order": "viewCount",
                                     "regionCode": country, "relevanceLanguage": language.split("-")[0],
                                     "publishedAfter": published_after, "maxResults": limit})
        ids = [item["id"]["videoId"] for item in found.get("items", []) if item.get("id", {}).get("videoId")]
        if not ids:
            return []
        data = self._get("videos", {"part": "snippet,statistics", "id": ",".join(ids)})
        videos = [self._video(item) for item in data.get("items", [])]
        return sorted(videos, key=lambda video: -video.views)

    def _get(self, resource: str, params: dict) -> dict:
        response = httpx.get(f"{API_URL}/{resource}", params={**params, "key": self.api_key}, timeout=self.timeout)
        response.raise_for_status()
        return response.json()

    def _video(self, item: dict) -> PopularVideo:
        snippet, statistics = item.get("snippet", {}), item.get("statistics", {})
        return PopularVideo(title=snippet.get("title", ""), channel=snippet.get("channelTitle", ""), category="",
                            views=int(statistics.get("viewCount", 0)), likes=int(statistics.get("likeCount", 0)),
                            comments=int(statistics.get("commentCount", 0)),
                            published=snippet.get("publishedAt", ""),
                            url=f"https://www.youtube.com/watch?v={item.get('id', '')}",
                            tags=snippet.get("tags", [])[:8])
